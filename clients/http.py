"""
HTTP 客户端基类 - 统一的 HTTP 请求处理

这个模块提供了一个通用的 HTTP 客户端类，用于与各种加密货币交易所 API 通信。

主要功能：
1. 统一的 HTTP 请求接口
2. 自动重试机制（网络错误、超时、服务器错误）
3. 超时控制
4. 错误日志记录
5. 会话管理（连接池）

使用示例：
    client = HttpClient(
        base_url="https://api.binance.com",
        timeout_seconds=30,
        max_retries=3,
        backoff_seconds=0.5,
    )
    data = client.get_json("/api/v3/ping")
"""

from __future__ import annotations

import logging
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# 获取当前模块的日志记录器
LOGGER = logging.getLogger(__name__)


class HttpClient:
    """
    HTTP 客户端基类

    为所有交易所 API 客户端提供统一的 HTTP 请求功能。
    实现了自动重试、超时控制、错误处理等通用功能。

    属性：
        base_url: API 基础 URL（不带末尾斜杠）
        timeout_seconds: 请求超时时间（秒）
        session: requests.Session 对象，用于连接池管理
    """

    def __init__(
        self,
        base_url: str,
        timeout_seconds: int,
        max_retries: int,
        backoff_seconds: float,
        default_headers: dict[str, str] | None = None,
    ) -> None:
        """
        初始化 HTTP 客户端

        参数：
            base_url: API 基础 URL（例如：https://api.binance.com）
            timeout_seconds: 请求超时时间（秒）
            max_retries: 最大重试次数
            backoff_seconds: 重试退避时间（指数退避的基数）
            default_headers: 默认请求头（可选）

        重试策略说明：
            - total: 总重试次数
            - connect: 连接错误重试次数
            - read: 读取错误重试次数
            - status: HTTP 状态码错误重试次数
            - backoff_factor: 退避因子，实际等待时间 = backoff_factor * (2^(重试次数-1))
                第1次重试: 0.5 * (2^0) = 0.5秒
                第2次重试: 0.5 * (2^1) = 1.0秒
                第3次重试: 0.5 * (2^2) = 2.0秒
                第4次重试: 0.5 * (2^3) = 4.0秒
            - status_forcelist: 触发重试的 HTTP 状态码
                408: Request Timeout（请求超时）
                425: Too Early（太早）
                429: Too Many Requests（请求过多）
                500: Internal Server Error（服务器内部错误）
                502: Bad Gateway（网关错误）
                503: Service Unavailable（服务不可用）
                504: Gateway Timeout（网关超时）
        """
        # 移除 URL 末尾的斜杠，确保 URL 格式统一
        # 例如："https://api.binance.com/" → "https://api.binance.com"
        self.base_url = base_url.rstrip("/")

        # 保存超时配置
        self.timeout_seconds = timeout_seconds

        # 创建 requests 会话对象
        # Session 对象会保持连接池，提高性能（复用 TCP 连接）
        self.session = requests.Session()

        # 如果提供了默认请求头，添加到会话中
        # 例如：{"User-Agent": "MyApp/1.0", "Accept": "application/json"}
        if default_headers:
            self.session.headers.update(default_headers)

        # 配置重试策略
        retry = Retry(
            total=max_retries,  # 总重试次数
            connect=max_retries,  # 连接错误重试次数
            read=max_retries,  # 读取错误重试次数
            status=max_retries,  # HTTP 状态码错误重试次数
            backoff_factor=backoff_seconds,  # 退避因子（指数退避）
            status_forcelist=(  # 触发重试的 HTTP 状态码
                408,  # Request Timeout
                425,  # Too Early
                429,  # Too Many Requests（重要：API 限流时自动重试）
                500,  # Internal Server Error
                502,  # Bad Gateway
                503,  # Service Unavailable
                504,  # Gateway Timeout
            ),
            allowed_methods=("GET",),  # 只对 GET 请求重试（安全方法）
            raise_on_status=False,  # 不在重试层抛出异常，由我们手动处理
        )

        # 创建 HTTP 适配器，应用重试策略
        adapter = HTTPAdapter(max_retries=retry)

        # 将适配器挂载到 HTTP 和 HTTPS
        # 这样所有的 http:// 和 https:// 请求都会使用这个适配器
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    def get_json(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """
        发送 GET 请求并返回 JSON 响应数据

        这是主要的 HTTP 请求方法，所有交易所客户端都会调用这个方法。

        参数：
            path: API 路径（例如："/api/v3/klines"）
            params: URL 查询参数（可选）
                例如：{"symbol": "BTCUSDT", "interval": "1m"}
                会转换为：?symbol=BTCUSDT&interval=1m

        返回：
            Any: JSON 响应数据（通常是 dict 或 list）

        异常：
            requests.exceptions.HTTPError: 当 HTTP 状态码 >= 400 时抛出
            requests.exceptions.Timeout: 请求超时时抛出
            requests.exceptions.ConnectionError: 连接失败时抛出
            json.JSONDecodeError: 响应不是有效的 JSON 时抛出

        示例：
            client = HttpClient(base_url="https://api.binance.com", ...)

            # 不带参数
            data = client.get_json("/api/v3/ping")

            # 带参数
            klines = client.get_json(
                "/api/v3/klines",
                params={"symbol": "BTCUSDT", "interval": "1m"}
            )
        """
        # 构建完整的 URL
        # 例如：base_url="https://api.binance.com", path="/api/v3/klines"
        # 结果：url="https://api.binance.com/api/v3/klines"
        url = f"{self.base_url}{path}"

        # 发送 GET 请求
        # params=None 时使用空字典 {}
        # timeout 设置超时时间
        response = self.session.get(
            url,
            params=params or {},
            headers=headers,
            timeout=self.timeout_seconds,
        )

        # 检查 HTTP 状态码，如果是错误状态码（>= 400）则记录日志并抛出异常
        if response.status_code >= 400:
            # 记录错误日志
            # 包含：URL、状态码、响应体（前500字符）
            LOGGER.error(
                "HTTP error url=%s status=%s body=%s",
                url,
                response.status_code,
                response.text[:500],  # 只记录前500字符，避免日志过大
            )
            # 抛出 HTTPError 异常
            # 这会中断程序执行，除非调用者捕获异常
            response.raise_for_status()

        # 解析并返回 JSON 响应
        # 如果响应不是有效的 JSON，会抛出 json.JSONDecodeError
        return response.json()

    def post_json(
        self,
        path: str,
        json_body: Any | None = None,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """Send a POST request and return the decoded JSON response."""
        url = f"{self.base_url}{path}"
        response = self.session.post(
            url,
            params=params or {},
            json=json_body,
            headers=headers,
            timeout=self.timeout_seconds,
        )

        if response.status_code >= 400:
            LOGGER.error(
                "HTTP error url=%s status=%s body=%s",
                url,
                response.status_code,
                response.text[:500],
            )
            response.raise_for_status()

        return response.json()
