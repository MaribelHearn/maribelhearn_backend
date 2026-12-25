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

from django.db.models import Case, When

from ..serializers import CategorySerializer
from ..models import Category
from ..cache import ObjectKeyConstructor, ListKeyConstructor


class DifficultyOrderingFilter(OrderingFilter):
    """
    Custom ordering filter that adds difficulty-based sorting.
    Implements custom sorting logic for Category difficulty levels.
    
    Adds two new ordering options:
    - 'difficulty' - Order by difficulty level (Easy, Normal, Hard, etc.)
    - '-difficulty' - Reverse difficulty order
    """
    def __init__(self, *args, **kwargs):
        """Initialize filter with custom sorting choices for difficulty"""
        super().__init__(*args, **kwargs)
        self.extra["choices"] += [
            ("difficulty", "Difficulty"),
            ("-difficulty", "Difficulty (descending)"),
        ]

    def get_ordering_value(self, param):
        """
        Convert ordering parameter to actual model field ordering
        
        Args:
            param (str): Ordering parameter from query string
            
        Returns:
            Case: Conditional expression for database ordering
        """
        old_param = param
        descending = param.startswith("-")
        param = param[1:] if descending else param
        multiplier = -1 if descending else 1

        diff_values = Category.Difficulty.values

        if param == "difficulty":
            preferred = Case(
                *(
                    When(difficulty=id, then=pos * multiplier)
                    for pos, id in enumerate(diff_values, start=1)
                )
            )
            return preferred
        else:
            return super().get_ordering_value(old_param)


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

    ordering = DifficultyOrderingFilter(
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
