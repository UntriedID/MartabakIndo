from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from articles.search import fuzzy_public_notes, search_public_notes
from forums.search import fuzzy_public_threads, search_public_threads


SEARCH_CATEGORIES = {
    "notes": ("Catatan", search_public_notes, fuzzy_public_notes),
    "forum": ("Forum", search_public_threads, fuzzy_public_threads),
}
SEARCH_PREVIEW_LIMIT = 4


def home(request: HttpRequest) -> HttpResponse:
    return render(request, "core/home.html")


@require_safe
def favicon(request: HttpRequest) -> HttpResponse:
    return redirect(static("articles/images/favicon.png"))


def _search_query(request: HttpRequest) -> str:
    return request.GET.get("q", "").replace("\x00", "").strip()[:100]


@require_safe
def search(request: HttpRequest) -> HttpResponse:
    query = _search_query(request)
    scope = request.GET.get("scope", "all")
    if scope not in SEARCH_CATEGORIES:
        scope = "all"

    groups = []
    page = None
    if query and scope == "all":
        for category, (label, lookup, fuzzy_lookup) in SEARCH_CATEGORIES.items():
            results = list(lookup(query)[:SEARCH_PREVIEW_LIMIT + 1]) or fuzzy_lookup(query)[:SEARCH_PREVIEW_LIMIT + 1]
            groups.append({
                "scope": category, "label": label,
                "results": results[:SEARCH_PREVIEW_LIMIT], "has_more": len(results) > SEARCH_PREVIEW_LIMIT,
            })
    elif query:
        label, lookup, fuzzy_lookup = SEARCH_CATEGORIES[scope]
        results = lookup(query)
        page = Paginator(results if results.exists() else fuzzy_lookup(query), 12).get_page(request.GET.get("page"))
        groups.append({"scope": scope, "label": label, "results": page.object_list})

    return render(request, "core/search.html", {
        "query": query, "scope": scope, "page_obj": page,
        "groups": [group for group in groups if group["results"]],
        "categories": [("all", "Semua")] + [(key, label) for key, (label, _, _) in SEARCH_CATEGORIES.items()],
    })


def _search_hit(category, result):
    if category == "notes":
        kind = result.get_post_type_display()
    else:
        kind = "Bounty" if result.is_bounty else "Forum"
    return {"title": result.title, "url": result.get_absolute_url(), "kind": kind}


@never_cache
@require_safe
def search_preview(request: HttpRequest) -> JsonResponse:
    query = _search_query(request)
    if len(query) < 2:
        return JsonResponse({"results": []})

    exact_hits = []
    fuzzy_hits = []
    for category, (_, lookup, fuzzy_lookup) in SEARCH_CATEGORIES.items():
        exact = list(lookup(query, compact=True)[:SEARCH_PREVIEW_LIMIT])
        exact_hits.extend(_search_hit(category, item) for item in exact)
        if len(exact) < SEARCH_PREVIEW_LIMIT:
            exact_ids = {item.pk for item in exact}
            similar = [item for item in fuzzy_lookup(query, compact=True) if item.pk not in exact_ids]
            fuzzy_hits.extend(
                _search_hit(category, item) for item in similar[:SEARCH_PREVIEW_LIMIT - len(exact)]
            )
    return JsonResponse({"results": exact_hits + fuzzy_hits})
