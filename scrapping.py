from datetime import datetime, timedelta

import scrapy


class AppleMusicSpider(scrapy.Spider):
    name = "apple_music"

    # --- CONFIGURATION ---
    START_DATE = "2025-01-01"
    END_DATE = "2025-11-19"
    BASE_URL = "https://kworb.net/apple_songs/archive/{}.html"

    custom_settings = {
        'FEEDS': {
            'apple_music_datal.csv': {
                'format': 'csv',
                'encoding': 'utf8',
                'overwrite': True,
            },
        },
        'CONCURRENT_REQUESTS': 16,
        'DOWNLOAD_DELAY': 0.5,
        'LOG_LEVEL': 'INFO',
        'ROBOTSTXT_OBEY': False,
    }

    def start_requests(self):
        start = datetime.strptime(self.START_DATE, "%Y-%m-%d")
        end = datetime.strptime(self.END_DATE, "%Y-%m-%d")

        current = start
        while current <= end:
            date_str = current.strftime("%Y%m%d")
            url = self.BASE_URL.format(date_str)

            yield scrapy.Request(url=url, callback=self.parse, meta={'date': date_str})

            current += timedelta(days=1)

    def parse(self, response):

        date_str = response.meta['date']

        table = response.css('table')
        if not table:
            self.logger.warning(f"No table found for {date_str}")
            return

        headers = table.css('th::text').getall()

        if not headers:
            return

        for row in table.css('tr:not(:first-child)'):
            cells = row.css('td, th')

            row_data = [c.css('::text').get(default='').strip() for c in cells]

            if len(row_data) == len(headers):
                item = dict(zip(headers, row_data))
                item['date'] = date_str

                yield item