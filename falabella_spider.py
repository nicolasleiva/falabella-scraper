"""
Falabella Product Scraper Spider
Extrae información detallada de productos desde Falabella Chile
"""
import scrapy
import json
import re
from urllib.parse import urlencode, urlparse, parse_qs
from datetime import datetime


class FalabellaSpider(scrapy.Spider):
    name = "falabella"
    allowed_domains = ["falabella.com"]
    
    # Configuración personalizable
    custom_settings = {
        'CONCURRENT_REQUESTS': 8,
        'DOWNLOAD_DELAY': 1,
        'RANDOMIZE_DOWNLOAD_DELAY': True,
        'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'ROBOTSTXT_OBEY': True,
        'COOKIES_ENABLED': True,
        'FEED_FORMAT': 'jsonlines',
        'FEED_URI': 'falabella_products_%(time)s.jsonl',
        'AUTOTHROTTLE_ENABLED': True,
        'AUTOTHROTTLE_START_DELAY': 1,
        'AUTOTHROTTLE_TARGET_CONCURRENCY': 2.0,
    }
    
    def __init__(self, queries=None, max_pages=5, *args, **kwargs):
        super(FalabellaSpider, self).__init__(*args, **kwargs)
        
        # Queries de búsqueda configurables
        if queries:
            self.queries = queries.split(',') if isinstance(queries, str) else queries
        else:
            self.queries = [
                'bloqueador transparente',
                'protector solar facial',
                'bloqueador isdin',
            ]
        
        self.max_pages = int(max_pages)
        self.base_url = "https://www.falabella.com/falabella-cl"
    
    def start_requests(self):
        """Genera las URLs iniciales para cada query"""
        for query in self.queries:
            search_url = f"{self.base_url}/search?Ntt={query.replace(' ', '+')}"
            yield scrapy.Request(
                url=search_url,
                callback=self.parse_search_results,
                meta={
                    'query': query,
                    'page': 1
                },
                dont_filter=True,
                errback=self.errback_httpbin
            )
    
    def errback_httpbin(self, failure):
        """Maneja errores en las requests"""
        self.logger.error(f'Error en request: {failure.value}')
    
    def parse_search_results(self, response):
        """Parsea la página de resultados de búsqueda"""
        query = response.meta['query']
        page = response.meta['page']
        
        self.logger.info(f"Scraping query '{query}' - Página {page}")
        
        # Selector de productos - intentar múltiples opciones
        products = response.css('div[class*="pod"]')
        
        if not products:
            products = response.css('[class*="ProductCard"]')
        
        if not products:
            products = response.css('li[class*="product"]')
        
        if not products:
            # Si no hay productos, puede ser que la estructura cambió
            self.logger.warning(f"No se encontraron productos para '{query}'")
            return
        
        position = (page - 1) * 20  # Asumiendo ~20 productos por página
        
        for idx, product in enumerate(products, start=1):
            position_in_page = position + idx
            
            # Extraer datos básicos del producto
            product_data = {
                'query': query,
                'position': position_in_page,
                'page': page,
                'scrape_timestamp': datetime.now().isoformat(),
            }
            
            try:
                # URL del producto
                product_url = product.css('a::attr(href)').get()
                if not product_url:
                    product_url = product.xpath('.//a/@href').get()
                
                if product_url and not product_url.startswith('http'):
                    product_url = response.urljoin(product_url)
                
                product_data['url'] = product_url
                
                # Extraer product_code (SKU) de la URL
                product_code = None
                if product_url:
                    # Buscar patrón de números largos en la URL (generalmente 8+ dígitos)
                    sku_match = re.search(r'/(\d{8,})', product_url)
                    if sku_match:
                        product_code = sku_match.group(1)
                
                product_data['product_code'] = product_code
                
                # Nombre del producto
                name = product.css('::text').getall()
                name = ' '.join([n.strip() for n in name if n.strip()])[:200]
                product_data['name'] = name if name else 'Unknown'
                
                # Marca
                brand = product.css('b::text').get()
                if not brand:
                    brand = product.xpath('.//span[contains(@class, "brand")]/text()').get()
                product_data['brand'] = brand.strip() if brand else None
                
                # Precios - mejorado
                price_current = None
                price_text = product.css('span::text').getall()
                for price in price_text:
                    if '$' in price or any(c.isdigit() for c in price):
                        cleaned = self.clean_price(price)
                        if cleaned and cleaned > 0:
                            price_current = cleaned
                            break
                product_data['price_current'] = price_current
                
                # Rating
                rating_text = product.css('[class*="rating"]::text').get()
                if rating_text:
                    rating_match = re.search(r'[\d.]+', rating_text)
                    if rating_match:
                        product_data['rating'] = float(rating_match.group(0))
                else:
                    product_data['rating'] = None
                
                # Descuento
                discount_text = product.css('[class*="discount"]::text').get()
                if discount_text:
                    discount_match = re.search(r'(\d+)%', discount_text)
                    if discount_match:
                        product_data['discount_percentage'] = int(discount_match.group(1))
                
                # Es promocionado
                product_data['is_promoted'] = bool(product.css('[class*="promoted"]').get())
                product_data['has_discount'] = 'discount_percentage' in product_data
                product_data['reviews_count'] = 0
                product_data['seller'] = 'Falabella'
                product_data['availability'] = 'disponible'
                
                yield product_data
            
            except Exception as e:
                self.logger.error(f"Error procesando producto: {e}")
                continue
        
        # Paginación simple
        if page < self.max_pages:
            query_encoded = query.replace(' ', '+')
            next_page_url = f"{self.base_url}/search?Ntt={query_encoded}&page={page + 1}"
            
            yield scrapy.Request(
                url=next_page_url,
                callback=self.parse_search_results,
                meta={
                    'query': query,
                    'page': page + 1
                },
                dont_filter=True
            )
    
    def parse_product_detail(self, response):
        """Extrae información detallada de la página del producto"""
        product_data = response.meta.get('product_data', {})
        
        try:
            # Código del producto
            product_code = None
            url_match = re.search(r'/(\d{8,})', response.url)
            if url_match:
                product_code = url_match.group(1)
            
            product_data['product_code'] = product_code
            
            # Intenta obtener especificaciones si existen
            description_texts = response.css('p::text, div[class*="description"] ::text').getall()
            description = ' '.join([t.strip() for t in description_texts if t.strip()])[:500]
            product_data['description'] = description if description else None
            
            # SPF si es un protector solar
            if 'spf' not in product_data.lower():
                spf_match = re.search(r'SPF\s*(\d+)', response.text, re.IGNORECASE)
                if spf_match:
                    product_data['spf'] = int(spf_match.group(1))
            
        except Exception as e:
            self.logger.error(f"Error en detalles del producto: {e}")
        
        yield product_data
    
    @staticmethod
    def clean_price(price_str):
        """Limpia y convierte el precio a número"""
        if not price_str:
            return None
        # Remover símbolos y convertir a número
        cleaned = re.sub(r'[^\d]', '', price_str)
        return int(cleaned) if cleaned else None


# Configuración para ejecutar con scrapy runspider
if __name__ == '__main__':
    from scrapy.crawler import CrawlerProcess
    
    process = CrawlerProcess()
    process.crawl(
        FalabellaSpider,
        queries='bloqueador transparente,protector solar facial',
        max_pages=3
    )
    process.start()