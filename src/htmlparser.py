from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import logging
from exceptions import ParseError



class HTMLParser():
    def extract_links(self, soup: BeautifulSoup, base_url: str) -> list[str]:
        elements = soup.find_all('a', href=True)

        links = []

        for element in elements:
            absolute_link = urljoin(base_url, element.get('href'))
            parsed = urlparse(absolute_link)
            if parsed.scheme in ('http', 'https') and parsed.hostname:
                links.append(absolute_link)
            else:
                continue

        return links


    def extract_text(self, soup: BeautifulSoup, selector: str | None = None) -> str:
        if selector is None:

            text = soup.get_text(separator=' ', strip=True)
            return text
        
        else:

            element = soup.select_one(selector)
            if element is not None:
                return element.get_text(separator=' ', strip=True)

        return ''


    async def parse_html(self, html: str, url: str) -> dict:
        try:
            soup = BeautifulSoup(html, 'html.parser')
        except Exception as e:
            raise ParseError(f"Error parsing HTML: {url}") from e

        links = self.error_safer(self.extract_links, soup, [], url)
        text = self.error_safer(self.extract_text, soup, "")
        images = self.error_safer(self.extract_images, soup, [])
        heading = self.error_safer(self.extract_headings, soup, [])
        tables = self.error_safer(self.extract_tables, soup, [])
        lists = self.error_safer(self.extract_lists, soup, [])

        metadata = self.error_safer(self.extract_metadata, soup, {})

        res = {
            'url': url,
            'title': metadata.get('title', ''),
            'text': text,
            'links': links,
            'images': images,
            'heading': heading,
            'tables': tables,
            'lists': lists,
            'metadata': metadata
            }

        return res


    def extract_metadata(self, soup: BeautifulSoup) -> dict:
        metadata = dict()

        title = soup.select_one('title')
        if title is not None:
            metadata['title'] = title.get_text(strip=True)

        description = soup.select_one('meta[name="description"]')
        if description is not None:
            metadata['description'] = description.get('content')

        author = soup.select_one('meta[name="author"]')
        if author is not None:
            metadata['author'] = author.get('content')

        keywords = soup.select_one('meta[name="keywords"]')
        if keywords is not None:
            metadata['keywords'] = keywords.get('content')

        return metadata


    def extract_images(self, soup: BeautifulSoup) -> list:
        images = []

        elements = soup.select('img')

        for element in elements:
            image = {
                'src': element.get('src', ' '),
                'alt': element.get('alt', ' ')
                }

            images.append(image)

        return images


    def extract_headings(self, soup: BeautifulSoup) -> list:
        headings = []

        elements = soup.select('h1, h2, h3')

        for element in elements:

            heading = {
                'tag': element.name,
                'text': element.get_text()
                }

            headings.append(heading)

        return headings


    def extract_tables(self, soup: BeautifulSoup) -> list:
        tables = []

        elements = soup.select('table')

        for element in elements:
            table = []

            rows = element.select('tr')

            for row in rows:
                cells = row.select('td, th')

                row_data = []

                for cell in cells:
                    row_data.append(cell.get_text(separator=' ', strip=True))

                table.append(row_data)

            tables.append(table)

        return tables


    def extract_lists(self, soup: BeautifulSoup) -> list[dict]:
        lists = []

        elements = soup.select('ul, ol')

        for element in elements:

            list_data = {
                'type': element.name,
                'items': [item.get_text(separator=' ', strip=True) for item in element.select('li')]
            }

            lists.append(list_data)

        return lists


    def error_safer(self, func, soup: BeautifulSoup, default_value, *args, **kwarg):
        try:
            res = func(soup, *args)
        except Exception as e:
            logging.error(f"Error in {func.__name__}: {e}")
            res = default_value

        return res

    












