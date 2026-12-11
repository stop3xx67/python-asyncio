from htmlparser import HTMLParser
from bs4 import BeautifulSoup
import pytest


@pytest.fixture
def parser():
    return HTMLParser()


def test_extract_text(parser):
    html = "<h1>Hello</h1><p>World</p>"
    soup = BeautifulSoup(html, 'html.parser')

    assert parser.extract_text(soup) == 'Hello World'


def test_invalid_text(parser):
    html = "<h1>Hello<p>World"
    soup = BeautifulSoup(html, 'html.parser')

    assert parser.extract_text(soup) == 'Hello World'


def test_extract_links(parser):
    html = """
        <a href="https://example.com/news">News</a>
        <a href="https://example.com/about">About</a>
        """
    soup = BeautifulSoup(html, 'html.parser')

    result = parser.extract_links(soup, 'https://example.com')

    assert result == [
        'https://example.com/news',
        'https://example.com/about'
        ]


def test_relatives_links(parser):
    html = """
        <a href="/news">News</a>
        <a href="/about">About</a>
        <a href="contacts">Contacts</a>
        """

    soup = BeautifulSoup(html, 'html.parser')

    result = parser.extract_links(soup, 'https://example.com')

    assert result == [
        'https://example.com/news',
        'https://example.com/about',
        'https://example.com/contacts'
        ]


def test_invalid_links(parser):
    html = """
        <a href="https://example.com/news">News</a>
        <a href="mailto:test@example.com">Email</a>
        <a href="javascript:void(0)">Button</a>
        <a href="ftp://example.com/file">File</a>
        <a href="/about">About</a>
    """

    soup = BeautifulSoup(html, 'html.parser')

    result = parser.extract_links(soup, 'https://example.com')

    assert result == [
        'https://example.com/news',
        'https://example.com/about'
        ]


@pytest.mark.asyncio
async def test_parse_html(parser):
    html = """
        <html>
            <head>
                <title>Test Page</title>
                <meta name="description" content="Test description">
            </head>
            </body>
            <body>
                <p>Hello World</p>
                <a href="/news">News</a>
                <a href="/about">About</a>
            </body>
        </html>
        """


    url = 'https://example.com'

    result = await parser.parse_html(html, url)

    assert result['url'] == url
    assert result['metadata']['title'] == 'Test Page'

    assert 'Hello World' in result['text']
    assert result['metadata']['description'] == 'Test description'

    assert 'https://example.com/news' in result['links']


