"""进程内共享的模型服务 HTTP 客户端，避免每次调用重复初始化连接与证书。"""
from openai import DefaultAsyncHttpxClient, DefaultHttpxClient

shared_async_http = DefaultAsyncHttpxClient()
shared_sync_http = DefaultHttpxClient()
