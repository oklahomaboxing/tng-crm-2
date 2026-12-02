"""Capability declarations only; no OAuth or publishing simulated as operational."""

from dataclasses import dataclass

PROVIDERS = {
    "facebook": ("Facebook", "https://developers.facebook.com/docs/"),
    "instagram": (
        "Instagram",
        "https://developers.facebook.com/docs/instagram-platform/",
    ),
    "tiktok": ("TikTok", "https://developers.tiktok.com/"),
    "youtube": ("YouTube", "https://developers.google.com/youtube/v3"),
    "threads": ("Threads", "https://developers.facebook.com/docs/threads/"),
    "linkedin": ("LinkedIn", "https://learn.microsoft.com/linkedin/"),
    "x": ("X", "https://docs.x.com/"),
    "pinterest": ("Pinterest", "https://developers.pinterest.com/"),
    "search_console": (
        "Google Search Console",
        "https://developers.google.com/webmaster-tools",
    ),
    "ga4": ("Google Analytics 4", "https://developers.google.com/analytics"),
    "business_profile": (
        "Google Business Profile",
        "https://developers.google.com/my-business",
    ),
    "google_ads": (
        "Google Ads",
        "https://developers.google.com/google-ads/api/docs/start",
    ),
    "trends": ("Authorized trend provider", "https://developers.google.com/search"),
    "bing": (
        "Bing Webmaster Tools",
        "https://www.bing.com/webmasters/help/webmaster-api-1e1f5ca4",
    ),
    "keywords": ("Authorized keyword provider", None),
}


@dataclass(frozen=True)
class UnavailableAdapter:
    provider: str

    def capabilities(self):
        name, docs = PROVIDERS[self.provider]
        return {
            "id": self.provider,
            "name": name,
            "status": "not_implemented",
            "connected": False,
            "analytics": False,
            "publishing": False,
            "oauth": False,
            "docs": docs,
            "notice": "Requires implementation, current API/permissions review and authorized account connection.",
        }

    def publish(self, *args, **kwargs):
        raise NotImplementedError("Publishing is unavailable in Phase 1")


def catalog():
    return [UnavailableAdapter(key).capabilities() for key in PROVIDERS]
