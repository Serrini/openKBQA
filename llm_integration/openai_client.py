import os
from typing import List, Dict, Optional
from dotenv import dotenv_values

try:
    from openai import OpenAI
    import httpx
except Exception:
    OpenAI = None
    httpx = None

# .env 文件路径（项目根目录）
_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
_ENV_FILE = os.path.join(_ROOT_DIR, '.env')
_ENV_CACHE: Optional[dict] = None


def _load_env() -> dict:
    """从项目根目录的 .env 文件读取配置。"""
    global _ENV_CACHE
    if _ENV_CACHE is None:
        _ENV_CACHE = dotenv_values(_ENV_FILE) or {}
    return _ENV_CACHE


def get_client():
    if OpenAI is None:
        raise RuntimeError("openai 未安装，请先 pip install openai")
    
    env = _load_env()
    api_key = env.get('OPENAI_API_KEY', '').strip()
    base_url = env.get('OPENAI_BASE_URL', '').strip()
    
    if not api_key:
        raise RuntimeError("缺少 OpenAI API Key，请在项目根目录的 .env 文件中设置 OPENAI_API_KEY")
    
    # 处理 base_url：如果设置了但格式不正确，进行修正
    if base_url:
        # 确保 base_url 以 /v1 结尾（OpenAI 兼容 API 的标准格式）
        base_url = base_url.rstrip('/')
        if not base_url.endswith('/v1'):
            base_url = f"{base_url}/v1"
    
    # 临时清除代理相关的环境变量，避免干扰 httpx 客户端初始化
    original_proxy_vars = {}
    proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy', 'ALL_PROXY', 'all_proxy']
    for var in proxy_vars:
        if var in os.environ:
            original_proxy_vars[var] = os.environ.pop(var)
    
    try:
        # 创建自定义 httpx 客户端，禁用代理和环境变量信任
        if httpx is not None:
            http_client = httpx.Client(trust_env=False)
        else:
            http_client = None
        
        client_kwargs = {
            'api_key': api_key
        }
        if http_client is not None:
            client_kwargs['http_client'] = http_client
        if base_url:
            client_kwargs['base_url'] = base_url
        
        return OpenAI(**client_kwargs)
    finally:
        # 恢复原始环境变量
        for var, value in original_proxy_vars.items():
            os.environ[var] = value


def chat_completion(messages: List[Dict[str, str]], model: str = None, temperature: float = 0.1) -> str:
    client = get_client()
    env = _load_env()
    model_name = model or env.get('OPENAI_MODEL', 'gpt-4o-mini').strip()
    
    try:
        resp = client.chat.completions.create(
            model=model_name,
            messages=messages,
            temperature=temperature,
        )
        return resp.choices[0].message.content or ""
    except Exception as e:
        # 提供更详细的错误信息
        base_url = env.get('OPENAI_BASE_URL', '').strip()
        error_msg = f"OpenAI API 调用失败: {str(e)}"
        if base_url:
            error_msg += f" (base_url: {base_url})"
        error_msg += f" (model: {model_name})"
        raise RuntimeError(error_msg) from e


