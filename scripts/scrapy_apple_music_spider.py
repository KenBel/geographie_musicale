"""Scrapy spider (outil).

Déplacé depuis `scrapping.py` pour garder la racine du projet plus clean.

Paramètres (via variables d'environnement):
- KWORB_START_DATE=YYYY-MM-DD
- KWORB_END_DATE=YYYY-MM-DD

Usage (exemple):
- scrapy runspider scripts/scrapy_apple_music_spider.py -o data/raw/apple_music_datal.csv
"""

from datetime import datetime, timedelta
import os

import scrapy


class AppleMusicSpider(scrapy.Spider):
    name = "apple_music"

    # --- CONFIGURATION ---
    START_DATE = os.getenv("KWORB_START_DATE", "2025-01-01")
    END_DATE = os.getenv("KWORB_END_DATE", "2025-11-19")
    BASE_URL = "https://kworb.net/apple_songs/archive/{}.html"

    # Note: output file is controlled by scrapy CLI (-o / -O) or FEEDS settings.
    custom_settings = {
        "CONCURRENT_REQUESTS": 16,
        "DOWNLOAD_DELAY": 0.5,
        "LOG_LEVEL": "INFO",
        "ROBOTSTXT_OBEY": False,
    }

    async def start(self):
        """Scrapy 2.13+ entrypoint (replaces deprecated start_requests)."""
        for req in self.start_requests():
            yield req

    def start_requests(self):
        start = datetime.strptime(self.START_DATE, "%Y-%m-%d")
        end = datetime.strptime(self.END_DATE, "%Y-%m-%d")

        current = start
        while current <= end:
            date_str = current.strftime("%Y%m%d")
            url = self.BASE_URL.format(date_str)

            yield scrapy.Request(url=url, callback=self.parse, meta={"date": date_str})

            current += timedelta(days=1)

    def parse(self, response, **kwargs):
        date_str = response.meta["date"]

        table = response.css("table")
        if not table:
            self.logger.warning(f"No table found for {date_str}")
            return

        headers = table.css("th::text").getall()
        if not headers:
            return

        for row in table.css("tr:not(:first-child)"):
            cells = row.css("td, th")
            row_data = [c.css("::text").get(default="").strip() for c in cells]

            if len(row_data) == len(headers):
                item = dict(zip(headers, row_data))
                item["date"] = date_str
                yield item
