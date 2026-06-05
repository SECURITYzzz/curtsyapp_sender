import asyncio
import json
import random
import ssl
from asyncio import Lock

import certifi
from aiohttp import ClientSession, ClientError, TCPConnector
from loguru import logger

from db import create_database
from utils import safe_get


class CurtsyappSender:
    def __init__(self, proxies: list[str], cookie: str) -> None:
        self.proxies: dict[str, int] = {proxy: 0 for proxy in proxies}
        self.cookie = cookie
        self.sellers: set[str] = set()
        self.mails_num: int = 0
        self.client_with_cookies: ClientSession | None = None
        self.client: ClientSession | None = None
        self.db = None
        self.proxy_lock = Lock()
        self.send_lock = Lock()
        self.sellers_check_lock = Lock()
        self.rate_limit_event: asyncio.Event | None = None
        self._stop_event: asyncio.Event | None = None
        self.message: str = ''

    async def start(self) -> None:
        cookie_dict = {
            pair.split("=", 1)[0]: pair.split("=", 1)[1]
            for pair in self.cookie.split("; ")
            if "=" in pair
        }
        ssl_context = ssl.create_default_context(cafile=certifi.where())

        self.client_with_cookies = ClientSession(
            cookies=cookie_dict,
            connector=TCPConnector(ssl=ssl_context)
        )
        self.client = ClientSession(
            connector=TCPConnector(ssl=ssl_context)
        )

        self.db = create_database()
        await self.db.connect()

        sellers = await self.db.get_all_users()
        self.sellers = set(sellers)

        self.rate_limit_event = asyncio.Event()
        self.rate_limit_event.set()

        self._stop_event = asyncio.Event()

    def request_stop(self) -> None:
        if self._stop_event:
            self._stop_event.set()

    @property
    def stopped(self) -> bool:
        return self._stop_event is not None and self._stop_event.is_set()

    async def stop(self) -> None:
        self.request_stop()
        if self.client:
            await self.client.close()
        if self.client_with_cookies:
            await self.client_with_cookies.close()
        if self.db:
            await self.db.close()

    async def start_sender_loop(self, message: str) -> None:
        self.message = message

        logger.info("Starting message sending...")

        await self.start()

        page_num = 4

        async def process_start_pages() -> None:
            while not self.stopped:
                for page in range(1, 4):
                    if self.stopped:
                        return
                    await self.process_page(page_num=page)

        async def process_remaining_pages() -> None:
            nonlocal page_num
            while not self.stopped:
                await self.process_page(page_num=page_num)
                page_num += 1

        try:
            await asyncio.gather(process_start_pages(), process_remaining_pages())
        finally:
            await self.stop()
            logger.info(f"Sending stopped. Total messages sent: {self.mails_num}")

    async def process_page(self, page_num: int) -> None:
        try:
            url = f"https://curtsyapp.com/api/feed/items?sort=recent&p={page_num}&itemsOnly=true"

            resp = await self.fetch("GET", url)

            if not resp:
                logger.warning(f"Empty response for page {page_num}")
                return

            items = resp.get('items') or []

            tasks = [self.process_item(item=item) for item in items]
            await asyncio.gather(*tasks)
        except Exception as exc:
            logger.error(f"Error processing page {page_num}: {exc}")

    async def process_item(self, item: dict) -> None:
        recipient_id = safe_get(item, 'owner', 'id')
        route = item.get('route')
        item_id = item.get('id')

        if not (recipient_id and route and item_id):
            logger.debug(f"Skipping item with missing fields | recipient_id={recipient_id} route={route} item_id={item_id}")
            return

        async with self.sellers_check_lock:
            if recipient_id in self.sellers:
                logger.debug(f"Skipping already-processed seller {recipient_id}")
                return
            else:
                self.sellers.add(recipient_id)

        item_url = f'https://curtsyapp.com/item/{route}/{item_id}'

        placeholders = {
            '{item_url}': item_url,
            '{item_id}': str(item_id),
        }

        # Parse only the fields whose placeholders are present in the template
        if '{name}' in self.message:
            placeholders['{name}'] = safe_get(item, 'owner', 'fullName') or ''

        if '{price}' in self.message:
            placeholders['{price}'] = safe_get(item, 'price') or ''

        if '{title}' in self.message:
            placeholders['{title}'] = safe_get(item, 'title') or ''

        if '{photo}' in self.message:
            placeholders['{photo}'] = await self._get_photo(item_id) or ''

        message = self.message
        for key, value in placeholders.items():
            message = message.replace(key, value)

        await self.send_message(message=message, recipient_id=recipient_id, item_url=item_url)

    async def _get_photo(self, item_id: str) -> str | None:
        try:
            url = f'https://curtsyapp.com/api/item/{item_id}'
            resp = await self.fetch('GET', url)
            return safe_get(resp, 'owner', 'avatar') if resp else None
        except Exception as exc:
            logger.error(f"Error fetching photo for item {item_id}: {exc}")
            return None

    async def send_message(self, message: str, recipient_id: str, item_url: str) -> None:
        try:
            await self.rate_limit_event.wait()

            url = "https://curtsyapp.com/api/messages/send-message"
            item_id = item_url.split('/')[-1]

            data = json.dumps({
                "text": message,
                "recipientId": recipient_id,
                "itemId": item_id
            })

            headers = {
                'accept': 'application/json, text/plain, */*',
                'accept-language': 'en-AU,en;q=0.9',
                'content-type': 'application/json',
                'origin': 'https://curtsyapp.com',
                'priority': 'u=1, i',
                'referer': item_url,
                'sec-ch-ua': '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
                'sec-ch-ua-mobile': '?0',
                'sec-ch-ua-platform': '"Windows"',
                'sec-fetch-dest': 'empty',
                'sec-fetch-mode': 'cors',
                'sec-fetch-site': 'same-origin',
                'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
                              'Chrome/131.0.0.0 Safari/537.36'
            }

            resp = await self.fetch("POST", url, data=data, headers=headers, use_cookies=True)

            if not resp:
                logger.warning(f"Empty response when sending message to {recipient_id}")
                self.sellers.discard(recipient_id)
                return

            if 'message' in resp:
                async with self.send_lock:
                    self.mails_num += 1
                    await self.db.add_to_blacklist(recipient_id)
                    logger.info(f"Messages sent: {self.mails_num}")
            else:
                self.sellers.discard(recipient_id)
        except Exception as exc:
            logger.error(f"Error sending message to {recipient_id}: {exc}")

    async def fetch(self,
                    method: str,
                    url: str,
                    max_retries: int = 5,
                    timeout: int = 120,
                    use_cookies: bool = False,
                    **kwargs) -> dict | str | None:
        for attempt in range(max_retries):
            if self.stopped:
                return None

            proxy = await self._random_proxy()

            if not proxy:
                return None

            proxy_url = 'http://' + proxy
            client = self.client_with_cookies if use_cookies else self.client

            try:
                async with client.request(method, url, proxy=proxy_url, timeout=timeout, **kwargs) as response:
                    formatted_response = await self._get_response(response)

                    if response.status in [200, 201]:
                        async with self.proxy_lock:
                            self.proxies[proxy] = 0
                        return formatted_response

                    elif response.status == 429:
                        logger.info(f"Rate limited. Waiting 15 sec... | {url}")
                        self.rate_limit_event.clear()
                        await asyncio.sleep(15)
                        self.rate_limit_event.set()

                    elif response.status == 500:
                        logger.info(f"Server error 500. Waiting 30 sec... | {url}")
                        await asyncio.sleep(30)

                    else:
                        log_dict = {
                            'url': url,
                            'status': response.status,
                            'response': formatted_response,
                            'request_data': kwargs
                        }
                        logger.error(f"Request error\n{log_dict}")

            except (asyncio.TimeoutError, ClientError) as exc:
                logger.warning(f"Attempt {attempt + 1}: {url} | proxy={proxy} | {exc}")
                await asyncio.sleep(2 ** attempt)
                async with self.proxy_lock:
                    if proxy in self.proxies:
                        self.proxies[proxy] += 1
                        if self.proxies[proxy] >= 3:
                            del self.proxies[proxy]
                            logger.info(f"Proxy {proxy} removed after 3 failed attempts")

        logger.error(f"All {max_retries} retries exhausted | {method} {url}")
        return None

    @staticmethod
    async def _get_response(response) -> dict | str:
        content_type = response.headers.get('Content-Type', '')
        if 'application/json' in content_type:
            return await response.json()
        return await response.text()

    async def _random_proxy(self) -> str | None:
        async with self.proxy_lock:
            if not self.proxies:
                logger.info("No proxies remaining")
                return None
            return random.choice(list(self.proxies.keys()))
