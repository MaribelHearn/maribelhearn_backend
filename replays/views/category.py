from rest_framework import viewsets
from rest_framework import permissions
from django_filters.rest_framework import DjangoFilterBackend
from django_filters import (
    FilterSet,
    CharFilter,
    MultipleChoiceFilter,
    OrderingFilter,
    ChoiceFilter,
)

from rest_framework_extensions.cache.mixins import CacheResponseMixin

from ..serializers import CategorySerializer
from ..models import Category
from ..cache import ObjectKeyConstructor, ListKeyConstructor


class CategoryFilter(FilterSet):
    """
    FilterSet for Category model
    
    Filters:
    - game: Filter by game short name
    - shot: Filter by shot type name
    - difficulty: Multi-select difficulty levels
    - type: Multi-select category types
    - route: Exact route match
    - region: Region filter
    - Custom ordering support
    """
    game = CharFilter(field_name="shot__game__short_name", lookup_expr="exact")
    release_date__lte = CharFilter(field_name="shot__game__release_date", lookup_expr="lte")
    shot = CharFilter(field_name="shot__name", lookup_expr="exact")
    difficulty = MultipleChoiceFilter(
        field_name="difficulty",
        choices=Category.Difficulty.choices,
        lookup_expr="exact",
    )
    type = MultipleChoiceFilter(
        field_name="type", choices=Category.CategoryType.choices
    )
    route = CharFilter(field_name="route")
    region = ChoiceFilter(field_name="region", choices=Category.Region.choices)

    ordering = OrderingFilter(
        fields=(
            ("shot__game__number", "game"),
            ("shot__order", "shot"),
            ("route", "route"),
            ("region", "region"),
        ),
    )


class CategoryViewSet(CacheResponseMixin, viewsets.ModelViewSet):
    """
    API endpoint for viewing and managing categories
    
    Provides full CRUD operations for Category records with:
    - Prefetched related game data
    - Authentication protection for write operations
    - Advanced filtering and ordering
    - Caching support
    """
    queryset = Category.objects.prefetch_related("shot__game")
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    filter_backends = [DjangoFilterBackend]
    filterset_class = CategoryFilter
    serializer_class = CategorySerializer
    object_cache_key_fun = ObjectKeyConstructor()
    list_cache_key_func = ListKeyConstructor()
