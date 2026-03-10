# clients/http.py 代码讲解

## 📚 概述

这是整个数据管道的**基础设施层**，所有交易所客户端（Binance、OKX、Coinbase、Gate.io）都依赖这个类来发送 HTTP 请求。

---

## 🏗️ 类结构

```python
class HttpClient:
    """HTTP 客户端基类"""
    
    def __init__(...)      # 初始化：配置 URL、超时、重试策略
    def get_json(...)      # 核心方法：发送 GET 请求并返回 JSON
```

---

## 📖 逐行讲解

### 1. 导入模块

```python
from __future__ import annotations  # Python 3.10+ 类型注解支持

import logging                      # 日志记录
from typing import Any              # 类型提示

import requests                     # HTTP 请求库
from requests.adapters import HTTPAdapter      # HTTP 适配器（用于重试）
from urllib3.util.retry import Retry           # 重试策略
```

---

### 2. 初始化方法 `__init__`

```python
def __init__(
    self,
    base_url: str,                          # API 基础 URL
    timeout_seconds: int,                   # 超时时间（秒）
    max_retries: int,                       # 最大重试次数
    backoff_seconds: float,                 # 退避时间基数
    default_headers: dict[str, str] | None, # 默认请求头
) -> None:
```

#### 2.1 URL 标准化

```python
self.base_url = base_url.rstrip("/")
```

**作用**：移除 URL 末尾的斜杠

**示例**：
```
输入: "https://api.binance.com/"
输出: "https://api.binance.com"

为什么？
- 确保 URL 格式统一
- 后续拼接路径时更方便：f"{base_url}{path}"
  例如：base_url="https://api.binance.com"
       path="/api/v3/ping"
       结果："https://api.binance.com/api/v3/ping"
```

---

#### 2.2 会话管理（连接池）

```python
self.session = requests.Session()
```

**为什么要用 Session？**

❌ **不使用 Session（每次创建新连接）**：
```python
# 每次请求都建立新的 TCP 连接
requests.get("https://api.binance.com/api/v3/ping")
requests.get("https://api.binance.com/api/v3/klines")
# → 2 次 TCP 握手，2 次 TLS 握手，性能差
```

✅ **使用 Session（复用连接）**：
```python
session = requests.Session()
session.get("https://api.binance.com/api/v3/ping")
session.get("https://api.binance.com/api/v3/klines")
# → 1 次 TCP 连接，复用，性能好
```

**优势**：
- 🚀 连接复用（Connection Pooling）
- 🚀 减少 TCP/TLS 握手开销
- 🚀 支持会话级别的 Cookie、Headers

---

#### 2.3 重试策略（核心功能）

```python
retry = Retry(
    total=max_retries,              # 总重试次数
    connect=max_retries,            # 连接错误重试次数
    read=max_retries,               # 读取错误重试次数
    status=max_retries,             # HTTP 状态码错误重试次数
    backoff_factor=backoff_seconds, # 退避因子
    status_forcelist=(408, 425, 429, 500, 502, 503, 504),
    allowed_methods=("GET",),
    raise_on_status=False,
)
```

**参数详解**：

| 参数 | 作用 | 示例 |
|------|------|------|
| `total` | 总重试次数 | 4 次 |
| `connect` | 连接失败重试 | DNS 解析失败、连接超时 |
| `read` | 读取失败重试 | 读取超时、连接断开 |
| `status` | 状态码重试 | 服务器返回 500、502 |
| `backoff_factor` | 指数退避基数 | 0.5 秒 |

---

**指数退避算法**：

```
重试等待时间 = backoff_factor * (2^(重试次数-1))

示例：backoff_factor = 0.5, max_retries = 4

第 1 次请求失败 → 等待 0.5 * (2^0) = 0.5 秒后重试
第 2 次重试失败 → 等待 0.5 * (2^1) = 1.0 秒后重试
第 3 次重试失败 → 等待 0.5 * (2^2) = 2.0 秒后重试
第 4 次重试失败 → 等待 0.5 * (2^3) = 4.0 秒后重试
总等待时间 = 0.5 + 1.0 + 2.0 + 4.0 = 7.5 秒
```

**为什么要指数退避？**
- ✅ 避免加重服务器负担
- ✅ 给服务器恢复时间
- ✅ 提高重试成功率

---

**触发重试的 HTTP 状态码**：

```python
status_forcelist=(408, 425, 429, 500, 502, 503, 504)
```

| 状态码 | 含义 | 原因 | 为什么重试 |
|--------|------|------|-----------|
| **408** | Request Timeout | 请求超时 | 服务器可能临时过载 |
| **425** | Too Early | 太早 | 服务器未准备好 |
| **429** | Too Many Requests | 请求过多（限流）| ⚠️ **重要**：API 限流，等待后重试 |
| **500** | Internal Server Error | 服务器内部错误 | 临时性错误 |
| **502** | Bad Gateway | 网关错误 | 上游服务故障 |
| **503** | Service Unavailable | 服务不可用 | 服务器维护/过载 |
| **504** | Gateway Timeout | 网关超时 | 上游服务超时 |

**不会重试的状态码**：
- 400 Bad Request（参数错误，重试也没用）
- 401 Unauthorized（认证失败，需要修复代码）
- 404 Not Found（资源不存在，重试也没用）

---

#### 2.4 挂载适配器

```python
adapter = HTTPAdapter(max_retries=retry)
self.session.mount("http://", adapter)   # HTTP 请求使用这个适配器
self.session.mount("https://", adapter)  # HTTPS 请求使用这个适配器
```

**作用**：将重试策略应用到所有 HTTP/HTTPS 请求

---

### 3. 核心方法 `get_json`

```python
def get_json(
    self,
    path: str,                      # API 路径
    params: dict[str, Any] | None,  # 查询参数
) -> Any:                           # 返回 JSON 数据
```

#### 3.1 构建 URL

```python
url = f"{self.base_url}{path}"
```

**示例**：
```
base_url = "https://api.binance.com"
path = "/api/v3/klines"

url = "https://api.binance.com/api/v3/klines"
```

---

#### 3.2 发送 GET 请求

```python
response = self.session.get(
    url,
    params=params or {},        # 查询参数
    timeout=self.timeout_seconds  # 超时时间
)
```

**查询参数示例**：
```python
params = {
    "symbol": "BTCUSDT",
    "interval": "1m",
    "limit": 100
}

# 自动转换为 URL 查询字符串
# https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1m&limit=100
```

---

#### 3.3 错误处理

```python
if response.status_code >= 400:
    LOGGER.error(
        "HTTP error url=%s status=%s body=%s",
        url,
        response.status_code,
        response.text[:500],  # 只记录前 500 字符
    )
    response.raise_for_status()  # 抛出 HTTPError 异常
```

**为什么只记录前 500 字符？**
- ✅ 避免日志文件过大
- ✅ 通常错误信息在前面
- ✅ 足够诊断问题

**`raise_for_status()` 的作用**：
```python
# 状态码 400-599 时抛出异常
# 状态码 200-399 时不抛出
```

---

#### 3.4 返回 JSON

```python
return response.json()
```

**解析流程**：
```
HTTP 响应 → JSON 字符串 → Python 对象（dict/list）
```

**示例**：
```python
# HTTP 响应体
{"symbol": "BTCUSDT", "price": "50000.00"}

# response.json() 返回
{
    "symbol": "BTCUSDT",
    "price": "50000.00"
}
```

---

## 🎯 完整使用示例

### 示例 1：基础使用

```python
# 创建客户端
client = HttpClient(
    base_url="https://api.binance.com",
    timeout_seconds=30,
    max_retries=3,
    backoff_seconds=0.5,
)

# 发送请求
data = client.get_json("/api/v3/ping")
# 返回：{}
```

---

### 示例 2：带查询参数

```python
# 创建客户端
client = HttpClient(
    base_url="https://api.binance.com",
    timeout_seconds=30,
    max_retries=3,
    backoff_seconds=0.5,
)

# 获取 BTCUSDT 的 1 分钟 K 线
klines = client.get_json(
    "/api/v3/klines",
    params={
        "symbol": "BTCUSDT",
        "interval": "1m",
        "limit": 10,
    }
)
# 返回：[[timestamp, open, high, low, close, volume, ...], ...]
```

---

### 示例 3：带默认请求头

```python
# 创建客户端（带 User-Agent）
client = HttpClient(
    base_url="https://api.exchange.coinbase.com",
    timeout_seconds=30,
    max_retries=3,
    backoff_seconds=0.5,
    default_headers={
        "User-Agent": "multi-exchange-pipeline/1.0",
        "Accept": "application/json",
    },
)

# 所有请求都会自动带上这些请求头
products = client.get_json("/products")
```

---

### 示例 4：错误处理

```python
from requests.exceptions import HTTPError, Timeout, ConnectionError

client = HttpClient(
    base_url="https://api.binance.com",
    timeout_seconds=30,
    max_retries=3,
    backoff_seconds=0.5,
)

try:
    data = client.get_json("/api/v3/klines", params={"symbol": "INVALID"})
except HTTPError as e:
    print(f"HTTP 错误: {e}")
    # 例如：404 Not Found
except Timeout as e:
    print(f"请求超时: {e}")
except ConnectionError as e:
    print(f"连接失败: {e}")
except Exception as e:
    print(f"其他错误: {e}")
```

---

## 🔧 重试机制演示

### 场景 1：API 限流（429 Too Many Requests）

```
第 1 次请求 → 429 错误 → 等待 0.5 秒
第 2 次重试 → 429 错误 → 等待 1.0 秒
第 3 次重试 → 200 成功 → 返回数据 ✅
```

---

### 场景 2：服务器临时故障（502 Bad Gateway）

```
第 1 次请求 → 502 错误 → 等待 0.5 秒
第 2 次重试 → 502 错误 → 等待 1.0 秒
第 3 次重试 → 502 错误 → 等待 2.0 秒
第 4 次重试 → 200 成功 → 返回数据 ✅
```

---

### 场景 3：网络连接失败

```
第 1 次请求 → ConnectionError → 等待 0.5 秒
第 2 次重试 → ConnectionError → 等待 1.0 秒
第 3 次重试 → 连接成功 → 返回数据 ✅
```

---

## 📊 性能优化

### 1. 连接复用

```python
# ❌ 差：每次创建新客户端
for _ in range(100):
    client = HttpClient(...)
    client.get_json("/api/v3/ping")
# → 100 次 TCP 连接

# ✅ 好：复用同一个客户端
client = HttpClient(...)
for _ in range(100):
    client.get_json("/api/v3/ping")
# → 1 次 TCP 连接，复用 100 次
```

---

### 2. 合理的超时设置

```python
# ❌ 太短：容易超时
timeout_seconds=5

# ✅ 合理：给服务器足够时间
timeout_seconds=30

# ❌ 太长：异常时等待过久
timeout_seconds=300
```

---

### 3. 合理的重试次数

```python
# ❌ 太少：容易失败
max_retries=1

# ✅ 合理：平衡成功率和性能
max_retries=3

# ❌ 太多：浪费时间
max_retries=10
```

---

## 🎨 设计模式

这个类使用了以下设计模式：

### 1. **适配器模式**（Adapter Pattern）
- `HTTPAdapter` 适配器封装了重试逻辑
- 客户端无需关心重试细节

### 2. **策略模式**（Strategy Pattern）
- `Retry` 对象定义了重试策略
- 可以灵活替换不同的重试策略

### 3. **模板方法模式**（Template Method）
- `get_json()` 定义了请求的标准流程
- 子类可以扩展但不会改变流程

---

## 🚀 扩展建议

### 1. 添加 POST 支持

```python
def post_json(
    self,
    path: str,
    json_data: dict[str, Any] | None = None,
) -> Any:
    url = f"{self.base_url}{path}"
    response = self.session.post(url, json=json_data, timeout=self.timeout_seconds)
    if response.status_code >= 400:
        LOGGER.error("HTTP error url=%s status=%s body=%s", url, response.status_code, response.text[:500])
        response.raise_for_status()
    return response.json()
```

---

### 2. 添加请求拦截器

```python
def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
    # 请求前拦截
    LOGGER.info("Request: %s%s", self.base_url, path)
    
    # 发送请求
    response = self.session.get(...)
    
    # 响应后拦截
    LOGGER.info("Response: status=%s", response.status_code)
    
    return response.json()
```

---

### 3. 添加请求/响应缓存

```python
from functools import lru_cache

@lru_cache(maxsize=100)
def get_json_cached(self, path: str, params_hash: str) -> Any:
    # 相同的请求只发送一次，后续从缓存读取
    return self.get_json(path, params)
```

---

## 📝 总结

### ✅ 优点

1. **统一接口**：所有交易所使用相同的 API
2. **自动重试**：提高请求成功率
3. **连接复用**：提升性能
4. **错误日志**：便于调试
5. **超时控制**：避免长时间等待

### 🎯 核心价值

**这个类是整个数据管道的基石！**

- ✅ 封装了复杂的 HTTP 细节
- ✅ 提供了简单易用的接口
- ✅ 自动处理常见错误
- ✅ 提高系统可靠性

### 🔗 依赖关系

```
HttpClient (基础层)
    ↓
BinanceClient / OkxClient / CoinbaseClient / GateClient (业务层)
    ↓
extract/*.py (数据提取层)
    ↓
jobs/*.py (任务调度层)
```

**没有 HttpClient，整个数据管道无法工作！**
