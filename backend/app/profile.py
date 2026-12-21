"""Creator profile check for Believability: skincare/beauty collabs in the creator's last 30 posts."""
import http.cookiejar, os, re
from . import config

AD_TAGS = {"ad", "collab", "sponsored", "paidpartnership", "partnership"}


def _session_cookies(tmp):
    txt = config.INSTAGRAM_COOKIES()
    if not txt.strip():
        return None
    path = os.path.join(tmp, "profile_cookies.txt")
    if not txt.lstrip().startswith("# Netscape"):
        txt = "# Netscape HTTP Cookie File\n" + txt
    with open(path, "w") as f:
        f.write(txt)
    os.chmod(path, 0o600)
    try:
        jar = http.cookiejar.MozillaCookieJar(path)
        jar.load(ignore_discard=True, ignore_expires=True)
        return {c.name: c.value for c in jar if "instagram.com" in c.domain}
    finally:
        os.remove(path)


def _is_beauty(text, brands):
    t = (text or "").lower()
    return any(b in t for b in brands)


def check(username, this_shortcode, settings, tmp, n_posts=30):
    """Returns dict(count, brands, checked, reason). count=None when the profile can't be read."""
    brands = [b.lower() for b in settings.get("skincare_brands", [])]
    if not username:
        return dict(count=None, brands=[], checked=0, reason="Username not in the reel's metadata.")
    cookies = _session_cookies(tmp)
    if not cookies or "sessionid" not in cookies:
        return dict(count=None, brands=[], checked=0,
                    reason="Profile not read: INSTAGRAM_COOKIES is not set (or has no sessionid).")
    try:
        import instaloader
        L = instaloader.Instaloader(quiet=True, download_pictures=False, download_videos=False,
                                    download_video_thumbnails=False, save_metadata=False, max_connection_attempts=1)
        L.load_session(cookies.get("ds_user_id", "cookie_user"), cookies)
        prof = instaloader.Profile.from_username(L.context, username)
        count, found, checked = 0, set(), 0
        for post in prof.get_posts():
            if post.shortcode == this_shortcode:
                continue
            checked += 1
            caption = post.caption or ""
            tags = {h.lower() for h in (post.caption_hashtags or [])}
            mentions = [m.lower() for m in (post.caption_mentions or [])]
            try:
                tagged = [u.lower() for u in (post.tagged_users or [])]
            except Exception:
                tagged = []
            try:
                sponsors = [s.username.lower() for s in (post.sponsor_users or [])]
            except Exception:
                sponsors = []
            paid = bool(getattr(post, "is_sponsored", False)) or bool(tags & AD_TAGS)
            beauty_accounts = [a for a in sponsors + mentions + tagged if _is_beauty(a, brands)]
            beauty = bool(beauty_accounts) or _is_beauty(caption, brands)
            # a collab = (paid label or ad hashtag, about skincare/beauty) OR a tagged skincare/beauty brand
            if (paid and beauty) or beauty_accounts:
                count += 1
                found.update(beauty_accounts or sponsors)
            if checked >= n_posts:
                break
        return dict(count=count, brands=sorted(found)[:20], checked=checked, reason="")
    except Exception as e:
        msg = str(e)
        if "429" in msg or "rate" in msg.lower() or "wait a few minutes" in msg.lower():
            reason = "Profile not read: Instagram is limiting requests."
        elif "login" in msg.lower() or "401" in msg or "403" in msg:
            reason = "Profile not read: Instagram refused the cookies (expired?)."
        else:
            reason = f"Profile not read: {type(e).__name__}."
        return dict(count=None, brands=[], checked=0, reason=reason)
