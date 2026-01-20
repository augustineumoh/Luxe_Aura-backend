# products/management/commands/load_products.py
from django.core.management.base import BaseCommand
from .models import Product

class Command(BaseCommand):
    help = 'Load initial products'

    def handle(self, *args, **kwargs):
        products = [
            {
                'id': 1,
                'name': "Miss Dior Rose N'Roses",
                'description': "A fresh and floral fragrance",
                'price': 93000,
                'category': 'perfume',
                'stock': 10,
            },
            {
                'id': 2,
                'name': "Narciso Rodriguez for Her",
                'description': "An elegant and sensual scent",
                'price': 98000,
                'category': 'perfume',
                'stock': 15,
            },
            # Add more products here...
        ]

        for product_data in products:
            Product.objects.update_or_create(
                id=product_data['id'],
                defaults={
                    'name': product_data['name'],
                    'description': product_data.get('description', ''),
                    'price': product_data['price'],
                    'category': product_data['category'],
                    'stock': product_data.get('stock', 10),
                }
            )
        
        self.stdout.write(self.style.SUCCESS('Successfully loaded products'))