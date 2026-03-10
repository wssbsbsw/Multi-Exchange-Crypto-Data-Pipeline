from google.cloud import storage
import pandas as pd
from io import BytesIO, StringIO

PROJECT_CODE = "project-0be95df1-1c4d-4660-998"
PROJECT_BUCKET = "5214_data_lake"

client = storage.Client(project=PROJECT_CODE)


def save_csv(df, path, save_index=True):
    '''
    Args:
        df: Dataframe to save
        path: Filepath to save on cloud, e.g. "datasets/xxx.csv"
        save_index: set to True if index to be saved, else False
    '''

    bucket = client.bucket(PROJECT_BUCKET)
    csv_buffer = StringIO()
    df.to_csv(csv_buffer, index=save_index)
    blob = bucket.blob(path)

    blob.upload_from_string(csv_buffer.getvalue(), content_type="text/csv")


def read_csv(path):
    '''
    Args:
        path: Filepath to be read from cloud, e.g. "datasets/xxx.csv"
    '''

    bucket = client.bucket(PROJECT_BUCKET)
    blob = bucket.blob(path)

    data = blob.download_as_bytes()

    return pd.read_csv(BytesIO(data))