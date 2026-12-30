from django.urls import path

from . import flowers, views

app_name = "products"

urlpatterns = [
    path("", views.product_list, name="list"),
    path("yeni-sezon/", views.product_list, {"season": True}, name="new_season"),
    path("search/", views.product_search_api, name="search_api"),
    path("category/<slug:slug>/", views.category_detail, name="by_category"),
    path("cesit/<slug:kind>/", flowers.flower_detail, name="flower"),
    path("<slug:slug>/", views.product_detail, name="detail"),
]
