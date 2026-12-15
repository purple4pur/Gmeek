import re
import sys
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from Gmeek import (
    BUILD_TIME_PATTERN,
    HEADER_ICONS,
    IconBase,
    i18n,
    i18nCN,
    i18nRU,
    labelClasses,
    pageIcons,
    parsePostConfig,
    postDescription,
    safeFileName,
    tagCounts,
    textColor,
)

TEMPLATES = ROOT / "templates"


def test_parse_post_config_accepts_lf_marker_on_first_line():
    body = '<!-- ##{"timestamp":1759593599}## -->\r\n\nPost body'
    assert parsePostConfig(body) == {"timestamp": 1759593599}


def test_parse_post_config_accepts_crlf_marker_on_last_line():
    body = "Post body\r\n\r\n##{\"style\":\"<b>x</b>\"}##"
    assert parsePostConfig(body) == {"style": "<b>x</b>"}


def test_parse_post_config_ignores_invalid_json(capsys):
    assert parsePostConfig("Text\n##{oops}##") == {}
    assert "Invalid post config JSON" in capsys.readouterr().out


def test_post_description_strips_marker_and_navigation():
    body = (
        '<!-- ##{"timestamp":1}## -->\n'
        "[<< Day1](/post/38.html) | [Day3 >>](/post/40.html)\n\n"
        "> 本篇由蓝蓝记录\n\n"
        "川西自驾正式开始第一天。后面还有。"
    )
    assert postDescription(body, "。") == "本篇由蓝蓝记录 川西自驾正式开始第一天。"


def test_post_description_splits_at_configured_separator():
    assert postDescription("First part. Second part.", ".") == "First part."


def test_post_description_drops_code_blocks():
    body = "## vcs\n\n```bash\n-full64 +v2k\n```\n\nRest of text。Tail。"
    assert postDescription(body, "。") == "vcs Rest of text。"


def test_safe_file_name_replaces_reserved_characters():
    assert safeFileName('a/b:c*?"<>|') == "a-b-c------"


@pytest.mark.parametrize(
    "background, expected",
    [("#FBCA04", "#1f2328"), ("#006b75", "#fff"), ("#0969da", "#fff")],
)
def test_text_color_picks_readable_ink(background, expected):
    assert textColor(background) == expected


def test_tag_counts_sort_by_count_then_name():
    posts = {
        "P1": {"labels": ["Dev", "Linux"]},
        "P2": {"labels": ["Dev"]},
        "P3": {"labels": ["Git"]},
        "P4": {"labels": ["Docker"]},
    }
    assert tagCounts(posts) == [["Dev", 2], ["Docker", 1], ["Git", 1], ["Linux", 1]]


def test_page_icons_merge_config_icons():
    icons = pageIcons(HEADER_ICONS + ["about", "unknown"], {"GitHub": "M0 0Z", "rss": "M1 1Z"})
    assert icons["about"] == IconBase["about"]
    assert icons["GitHub"] == "M0 0Z"
    assert icons["rss"] == "M1 1Z"
    assert "unknown" not in icons


def test_label_classes_keep_only_hex_colors():
    classes = labelClasses({"生活记录": "#FBCA04", "Dev": "#303030", "Bad": "red; }", "None": None})
    assert classes == {"生活记录": "c-fbca04", "Dev": "c-303030"}


# ---------- Template render tests ----------


@pytest.fixture
def env():
    return Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))


@pytest.fixture
def post_entry():
    return {
        "labels": ["Dev", "Git"],
        "postTitle": "Git <Submodule>",
        "postUrl": "post/7.html",
        "createdDate": "2024-11-02",
        "top": 0,
        "commentNum": 1,
    }


@pytest.fixture
def blog_base(post_entry):
    return {
        "title": "Blog",
        "displayTitle": "Blog",
        "subTitle": "Make it simple.",
        "homeUrl": "https://example.com",
        "avatarUrl": "avatar.jpg",
        "faviconUrl": "favicon.png",
        "ogImage": "",
        "i18n": "EN",
        "themeMode": "manual",
        "primerCSS": "",
        "allHead": "",
        "head": "",
        "style": "",
        "script": "",
        "indexStyle": "",
        "indexScript": "",
        "linkPrefix": "",
        "exlink": {},
        "singeListJson": {},
        "postListJson": {"P7": post_entry},
        "tagCounts": [["Dev", 1], ["Git", 1]],
        "startSite": "10/23/2024",
        "filingNum": "",
        "sourceCodeUrl": "https://github.com/owner/repo",
        "build_time": "2026-12-14T10:00:00+08:00",
        "bottomText": "",
        "needComment": 1,
        "showPostSource": 1,
        "pageNum": 1,
        "totalPages": 1,
    }


def render_post(env, blog_base, body, **extra):
    base = dict(blog_base)
    base.update(
        {
            "postNum": "P7",
            "postTitle": "Git <Submodule>",
            "postUrl": "post/7.html",
            "linkPrefix": "../",
            "description": 'desc "quoted"',
            "postBody": body,
            "commentNum": 1,
            "postSourceUrl": "https://github.com/owner/repo/issues/7",
            "repoName": "owner/repo",
            "highlight": 1 if "<pre" in body else 0,
        }
    )
    base.update(extra)
    keys = HEADER_ICONS + (["copy", "check"] if base["highlight"] else [])
    return env.get_template("post.html").render(blogBase=base, postListJson={}, i18n=i18n, IconList=pageIcons(keys, {}))


def render_home(env, blog_base, posts):
    return env.get_template("plist.html").render(
        blogBase=blog_base, postListJson=posts, i18n=i18n, IconList=pageIcons(HEADER_ICONS + ["search", "pin"], {})
    )


def test_base_layout_has_no_primer_and_early_color_scheme(env, blog_base):
    html = render_post(env, blog_base, "<p>Body</p>")
    assert "primer" not in html.lower()
    assert html.index('<meta name="color-scheme" content="light dark">') < html.index("<style>")
    assert html.index('localStorage.getItem("meek_theme")') < html.index("<style>")


def test_base_layout_skip_link_is_first_focusable(env, blog_base):
    html = render_post(env, blog_base, "<p>Body</p>")
    body = html[html.index("<body>"):]
    first = re.search(r"<(a|button|input|select|textarea|summary)\b[^>]*>", body).group(0)
    assert 'class="skip-link' in first
    assert 'href="#content"' in first
    assert '<main id="content">' in body


def test_base_layout_icons_are_inline_and_toggle_follows_theme_mode(env, blog_base):
    blog_base["exlink"] = {"GitHub": "https://github.com/owner"}
    html = render_post(env, blog_base, "<p>Body</p>")
    assert IconBase["rss"] in html
    assert IconBase["link"] in html
    assert 'aria-label="GitHub"' in html
    assert 'id="themeToggle"' in html
    blog_base["themeMode"] = "fix"
    html = render_post(env, blog_base, "<p>Body</p>")
    assert 'id="themeToggle"' not in html
    assert "meek_theme" not in html


def test_footer_build_time_matches_ignore_pattern(env, blog_base):
    html = render_post(env, blog_base, "<p>Body</p>")
    assert "© 2026" in html
    assert len(re.findall(BUILD_TIME_PATTERN, html)) == 1
    assert "2026-12-14T10:00:00+08:00" not in re.sub(BUILD_TIME_PATTERN, "", html)


def test_home_page_groups_pinned_and_years(env, blog_base):
    posts = {
        "P9": {"labels": ["Live"], "postTitle": "Pinned post", "postUrl": "post/9.html", "createdDate": "2026-03-19", "top": 1},
        "P8": {"labels": ["Dev", "Linux"], "postTitle": "New post", "postUrl": "post/8.html", "createdDate": "2026-12-01", "top": 0},
        "P7": {"labels": ["Dev"], "postTitle": "Old post", "postUrl": "post/7.html", "createdDate": "2025-08-02", "top": 0},
        "P6": {"labels": ["Git"], "postTitle": "Older post", "postUrl": "post/6.html", "createdDate": "2024-11-02", "top": 0},
    }
    blog_base["postListJson"] = posts
    blog_base["tagCounts"] = tagCounts(posts)
    html = render_home(env, blog_base, posts)
    assert [re.sub(r"<[^>]+>", "", heading) for heading in re.findall(r"<h2>(.*?)</h2>", html)] == ["Pinned", "2026", "2025", "2024"]
    pinned = html[html.index('<h2><svg class="pin"'):html.index("<h2>2026</h2>")]
    assert IconBase["pin"] in pinned
    assert ">2026-03-19</time>" in pinned
    assert "Pinned post" in pinned
    assert html.count("Pinned post") == 1
    assert ">12-01</time>" in html
    buttons = re.findall(r'<button type="button" class="tag-btn" data-tag="([^"]*)"', html)
    assert buttons == [""] + [tag for tag, _ in blog_base["tagCounts"]]
    assert '<span class="count">2</span>' in html
    assert 'href="#tag=Dev"' in html
    assert 'aria-live="polite"' in html
    assert "history.replaceState" in html
    assert 'class="pager"' not in html


def test_home_page_pager_shows_for_multiple_pages(env, blog_base, post_entry):
    blog_base.update({"pageNum": 2, "totalPages": 3})
    html = render_home(env, blog_base, {"P7": post_entry})
    assert 'href="index.html" rel="prev"' in html
    assert 'href="page3.html" rel="next"' in html


def test_tag_dots_use_label_color_classes(env, blog_base, post_entry):
    blog_base["labelClassDict"] = labelClasses({"Dev": "#303030", "Git": "#F54D27", "Other": "#303030"})
    home = render_home(env, blog_base, {"P7": post_entry})
    assert "<style>.c-303030{--tag:#303030}.c-f54d27{--tag:#f54d27}</style>" in home
    assert '<button type="button" class="tag-btn c-303030" data-tag="Dev" aria-pressed="false"><span class="dot" aria-hidden="true"></span>Dev' in home
    assert '<a class="row-tag c-f54d27" href="#tag=Git"><span class="dot" aria-hidden="true"></span>Git</a>' in home
    post = render_post(env, blog_base, "<p>Body</p>")
    assert '<a class="c-303030" href="../index.html#tag=Dev"><span class="dot" aria-hidden="true"></span>Dev</a>' in post


def test_tag_dots_without_label_colors(env, blog_base, post_entry):
    home = render_home(env, blog_base, {"P7": post_entry})
    assert "--tag:#" not in home
    assert '<span class="dot" aria-hidden="true"></span>Dev' in home


def test_post_page_has_toc_with_three_headings(env, blog_base):
    html = render_post(env, blog_base, "<h2>A</h2><p>x</p><h2>B</h2><h3>B1</h3>")
    assert 'id="tocSide"' in html
    assert 'id="tocInline"' in html
    assert "<details class=\"toc toc-inline\" id=\"tocInline\" hidden>" in html


def test_post_page_has_no_toc_with_two_headings(env, blog_base):
    html = render_post(env, blog_base, "<h2>A</h2><p>x</p><h2>B</h2>")
    assert 'id="tocSide"' not in html
    assert 'id="tocInline"' not in html


def test_post_page_metadata_comments_and_escaping(env, blog_base):
    html = render_post(env, blog_base, "<p>Body</p>", bottomText="Published under CC-BY-SA")
    assert '<time datetime="2024-11-02">2024-11-02</time>' in html
    assert 'href="../index.html#tag=Dev"' in html
    assert 'href="https://github.com/owner/repo/issues/7"' in html
    assert "Git &lt;Submodule&gt;" in html
    assert "<Submodule>" not in html
    assert "<p>Body</p>" in html
    assert 'class="bottom-text">Published under CC-BY-SA' in html
    assert '<span class="count">(1)</span>' in html
    assert '"owner/repo"' in html
    assert 'id="copyTemplate"' not in html


def test_post_page_code_blocks_get_copy_template(env, blog_base):
    html = render_post(env, blog_base, '<pre class="notranslate"><code>ls</code></pre>')
    assert 'id="copyTemplate"' in html
    assert 'command="--copy"' in html
    assert IconBase["copy"] in html
    assert IconBase["check"] in html
    assert 'role="status"' in html


def test_post_template_reads_single_page_metadata(env, blog_base):
    blog_base["postListJson"] = {}
    blog_base["singeListJson"] = {
        "P2": {"labels": ["About"], "postTitle": "About <b>", "postUrl": "About.html", "createdDate": "2026-01-02", "commentNum": 0}
    }
    html = render_post(env, blog_base, "<p>Body</p>", postNum="P2", postTitle="About <b>", needComment=0, linkPrefix="")
    assert "2026-01-02" in html
    assert "About &lt;b&gt;" in html
    assert "<b>" not in html
    assert 'href="About.html"' in html
    assert 'id="commentsButton"' not in html


def test_tag_page_redirects_to_home(env, blog_base):
    html = env.get_template("tag.html").render(blogBase=blog_base, postListJson={}, i18n=i18n, IconList={})
    assert "location.replace(" in html
    assert '"#tag=" + encodeURIComponent(tag)' in html
    assert '<noscript><p><a href="index.html">' in html


PRIMER_CLASSES = {
    "btn", "btn-invisible", "btn-block", "Label", "LabelName", "LabelTime", "Counter", "SideNav", "SideNav-item",
    "SideNav-icon", "octicon", "AnimatedEllipsis", "circle", "d-flex", "d-none", "flex-items-center",
    "flex-justify-between", "position-relative", "position-absolute", "overflow-auto", "float-left", "float-right",
    "form-control", "subnav-search", "paginate-container", "pagination", "border",
}


def test_templates_use_no_primer_classes_or_inline_styles():
    for path in TEMPLATES.glob("*.html"):
        text = path.read_text(encoding="utf-8")
        for value in re.findall(r'class="([^"]*)"', text):
            assert not set(value.split()) & PRIMER_CLASSES, (path.name, value)
        assert not re.search(r"\sstyle=", text), path.name


def test_templates_use_known_i18n_keys():
    used = set()
    for path in TEMPLATES.glob("*.html"):
        used |= set(re.findall(r"i18n\['(\w+)'\]", path.read_text(encoding="utf-8")))
    assert used
    for table in (i18n, i18nCN, i18nRU):
        assert used <= set(table), used - set(table)
        assert set(table) == set(i18n)


def test_stylesheet_is_inline_and_unescaped(env, blog_base):
    html = render_post(env, blog_base, "<p>Body</p>")
    style = html[html.index("<style>"):html.index("</style>")]
    assert ':root:has(> head > meta[name="color-scheme"][content="dark"])' in style
    assert "&gt;" not in style
    assert "&#34;" not in style
