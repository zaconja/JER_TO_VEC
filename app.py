import asyncio
import json
import os
import random
import smtplib
import ssl
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Optional

import requests
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright


@dataclass
class TelegramConfig:
    bot_token: str
    chat_id: str


@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    username: str
    password: str
    from_email: str
    to_email: str


@dataclass
class WebhookConfig:
    url: str


@dataclass
class MonitorConfig:
    url: str
    status_selector: str
    available_keywords: list[str]
    unavailable_keywords: list[str]
    check_interval_min_seconds: int
    check_interval_max_seconds: int
    page_timeout_seconds: int
    notify_cooldown_minutes: int
    telegram: Optional[TelegramConfig] = None
    email: Optional[EmailConfig] = None
    webhook: Optional[WebhookConfig] = None


class ReservationMonitor:
    def __init__(self, config: MonitorConfig) -> None:
        self.config = config
        self._last_state: Optional[bool] = None
        self._last_notification_at: Optional[datetime] = None

    async def fetch_status_text(self) -> str:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(locale="hr-HR")
            page = await context.new_page()
            try:
                await page.goto(self.config.url, timeout=self.config.page_timeout_seconds * 1000)
                await page.wait_for_load_state("networkidle", timeout=self.config.page_timeout_seconds * 1000)
                await page.wait_for_selector(self.config.status_selector, timeout=self.config.page_timeout_seconds * 1000)
                status_node = page.locator(self.config.status_selector).first
                text = (await status_node.inner_text()).strip()
                return text
            except PlaywrightTimeoutError:
                return ""
            finally:
                await context.close()
                await browser.close()

    def is_available(self, text: str) -> bool:
        lowered = text.lower()
        has_unavailable = any(keyword.lower() in lowered for keyword in self.config.unavailable_keywords)
        has_available = any(keyword.lower() in lowered for keyword in self.config.available_keywords)
        return has_available and not has_unavailable

    def should_notify(self) -> bool:
        if self._last_notification_at is None:
            return True

        elapsed = datetime.now() - self._last_notification_at
        return elapsed.total_seconds() >= self.config.notify_cooldown_minutes * 60

    def build_message(self, available: bool, status_text: str) -> str:
        status = "✅ Stol je dostupan" if available else "❌ Trenutno nema slobodnih stolova"
        return (
            f"{status}\n"
            f"Vrijeme provjere: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"URL: {self.config.url}\n"
            f"Status tekst: {status_text or 'nema podataka'}"
        )

    def notify(self, message: str) -> None:
        if self.config.telegram:
            self.notify_telegram(message)

        if self.config.email:
            self.notify_email(message)

        if self.config.webhook:
            self.notify_webhook(message)

        self._last_notification_at = datetime.now()

    def notify_telegram(self, message: str) -> None:
        assert self.config.telegram
        url = f"https://api.telegram.org/bot{self.config.telegram.bot_token}/sendMessage"
        requests.post(url, json={"chat_id": self.config.telegram.chat_id, "text": message}, timeout=10)

    def notify_email(self, message: str) -> None:
        assert self.config.email
        cfg = self.config.email
        email = EmailMessage()
        email["From"] = cfg.from_email
        email["To"] = cfg.to_email
        email["Subject"] = "Pink Pig - status rezervacije"
        email.set_content(message)

        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(cfg.smtp_host, cfg.smtp_port, context=context) as server:
            server.login(cfg.username, cfg.password)
            server.send_message(email)

    def notify_webhook(self, message: str) -> None:
        assert self.config.webhook
        requests.post(self.config.webhook.url, json={"message": message}, timeout=10)

    async def run(self) -> None:
        print("Pokrenut monitor rezervacija.")

        while True:
            status_text = await self.fetch_status_text()
            available = self.is_available(status_text)
            state_changed = self._last_state is None or available != self._last_state

            if state_changed or (available and self.should_notify()):
                msg = self.build_message(available, status_text)
                self.notify(msg)
                print(msg)

            self._last_state = available
            wait_seconds = random.randint(
                self.config.check_interval_min_seconds,
                self.config.check_interval_max_seconds,
            )
            await asyncio.sleep(wait_seconds)


def load_config(path: str) -> MonitorConfig:
    data = json.loads(Path(path).read_text(encoding="utf-8"))

    telegram = None
    if data.get("telegram"):
        telegram = TelegramConfig(**data["telegram"])

    email = None
    if data.get("email"):
        email = EmailConfig(**data["email"])

    webhook = None
    if data.get("webhook"):
        webhook = WebhookConfig(**data["webhook"])

    return MonitorConfig(
        url=data["url"],
        status_selector=data["status_selector"],
        available_keywords=data["available_keywords"],
        unavailable_keywords=data["unavailable_keywords"],
        check_interval_min_seconds=data["check_interval_min_seconds"],
        check_interval_max_seconds=data["check_interval_max_seconds"],
        page_timeout_seconds=data.get("page_timeout_seconds", 25),
        notify_cooldown_minutes=data.get("notify_cooldown_minutes", 30),
        telegram=telegram,
        email=email,
        webhook=webhook,
    )


def main() -> None:
    config_path = os.getenv("MONITOR_CONFIG", "config.json")
    cfg = load_config(config_path)
    monitor = ReservationMonitor(cfg)
    asyncio.run(monitor.run())


if __name__ == "__main__":
    main()
