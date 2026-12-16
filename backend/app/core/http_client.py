import asyncio
from typing import Any, Dict, Optional
import httpx
from app.core.config import settings
from app.core.logging import logger


class UpstreamAPIError(Exception):
    def __init__(self, provider: str, message: str, status_code: Optional[int] = None):
        self.provider = provider
        self.status_code = status_code
        super().__init__(f"{provider}: {message}")


async def fetch_json_with_retry(
    url: str,
    *,
    provider: str = "UpstreamAPI",
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: Optional[float] = None,
    retries: Optional[int] = None,
) -> Dict[str, Any]:
    effective_timeout = timeout or settings.HTTP_TIMEOUT_SECONDS
    max_retries = settings.HTTP_MAX_RETRIES if retries is None else retries

    last_exc: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            async with httpx.AsyncClient(timeout=effective_timeout) as client:
                response = await client.get(url, params=params, headers=headers)
                if response.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            last_exc = UpstreamAPIError(
                provider,
                f"HTTP {exc.response.status_code} from upstream service",
                status_code=exc.response.status_code,
            )
            if exc.response.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
                await asyncio.sleep(0.5 * (attempt + 1))
                continue
            break
        except (httpx.TimeoutException, httpx.RequestError) as exc:
            last_exc = UpstreamAPIError(provider, f"Network error: {type(exc).__name__}")
            if attempt < max_retries:
                await asyncio.sleep(0.5 * (attempt + 1))
                continue
            break

    logger.warning("Upstream call failed (%s): %s", provider, last_exc)
    if last_exc:
        raise last_exc
    raise UpstreamAPIError(provider, "Unknown upstream failure")
