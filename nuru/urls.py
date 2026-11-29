"""
URL configuration for nuru project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.Django project.com/en/6.1/topics/http/urls/
"""
from django.contrib import admin
from django.urls import path, include
from django.contrib.sitemaps.views import sitemap
from django.http import HttpResponse

# Import your app sitemaps here if you have them.
# Example: from core.sitemaps import StaticViewSitemap, ProductSitemap
sitemaps = {
    # 'static': StaticViewSitemap,
    # 'products': ProductSitemap,
}

def robots_txt_view(request):
    """
    Dynamically serves robots.txt instructions for search engine crawlers.
    """
    content = (
        "User-agent: *\n"
        "Disallow: /admin/\n"
        "Disallow: /api/\n"
        "Disallow: /profile/dashboard/\n"
        "Allow: /\n\n"
        "Sitemap: https://yourdomain.com/sitemap.xml\n"
    )
    return HttpResponse(content, content_type="text/plain")


urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Include your app-level URLs (where your ViewSets, auth views, etc. live)
    path('', include('core.urls')),  # Replace 'core.urls' with your actual app name if different

    # SEO: Robots.txt endpoint
    path('robots.txt', robots_txt_view, name='robots_txt'),

    # SEO: XML Sitemaps endpoint
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.sitemap'),
]
