"""Tests for src.dashboard security helpers (SSRF guard, source badge HTML)."""

import sys
import os

# Make src importable without going through the Streamlit runtime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _import_dashboard_helpers():
    """Import _validate_source_url and _source_badge_html without triggering
    st.set_page_config (which requires a running Streamlit server)."""
    src_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "src", "dashboard.py",
    )
    import ast
    with open(src_path) as f:
        tree = ast.parse(f.read())
    # Pull the dict + functions we need
    funcs = [
        ast.unparse(node) for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in {
            "_validate_source_url", "_source_badge_html",
        }
    ]
    # Also extract SOURCE_COLORS dict + DEFAULT_SOURCE_COLOR
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id in {
                    "SOURCE_COLORS", "DEFAULT_SOURCE_COLOR",
                }:
                    funcs.append(ast.unparse(node))

    ns: dict = {}
    import html as _html
    ns["html"] = _html
    exec("\n".join(funcs), ns)
    return ns["_validate_source_url"], ns["_source_badge_html"]


validate, badge = _import_dashboard_helpers()


class TestValidateSourceUrl:
    def test_valid_https(self):
        assert validate("https://feeds.bbci.co.uk/ukrainian/rss.xml") is None

    def test_valid_http(self):
        assert validate("http://example.com/feed.xml") is None

    def test_empty_url(self):
        err = validate("")
        assert err is not None
        assert "пустой" in err

    def test_block_loopback_hostname(self):
        err = validate("http://localhost/admin")
        assert err and "localhost" in err

    def test_block_127_0_0_1(self):
        err = validate("http://127.0.0.1:8080/")
        assert err and "127.0.0.1" in err

    def test_block_aws_metadata_ip(self):
        err = validate("http://169.254.169.254/latest/meta-data/")
        assert err and "169.254.169.254" in err

    def test_block_private_192_168(self):
        err = validate("http://192.168.1.1/admin")
        assert err and "192.168.1.1" in err

    def test_block_private_10_0_0_0(self):
        err = validate("http://10.0.0.5/")
        assert err and "10.0.0.5" in err

    def test_block_internal_tld(self):
        err = validate("http://api.internal/health")
        assert err and "internal" in err

    def test_block_local_tld(self):
        err = validate("http://printer.local/")
        assert err and "local" in err

    def test_block_ftp_scheme(self):
        err = validate("ftp://example.com/feed")
        assert err and "ftp" in err

    def test_block_javascript_scheme(self):
        err = validate("javascript:alert(1)")
        assert err and "javascript" in err

    def test_block_file_scheme(self):
        err = validate("file:///etc/passwd")
        assert err and "file" in err

    def test_block_ipv6_loopback(self):
        err = validate("http://[::1]/")
        assert err and "::1" in err


class TestSourceBadgeHtml:
    def test_escapes_html_in_name(self):
        out = badge("<img src=x onerror=alert(1)>")
        assert "<img" not in out
        assert "&lt;img" in out

    def test_escapes_quotes(self):
        # html.escape() with default flags only escapes &, <, >. To catch
        # quote-based XSS, html.escape(name, quote=True) would be needed — but
        # here name is in HTML text content (between tags), not an attribute,
        # so attribute-style escaping is overkill. Verify the *content* is escaped.
        out = badge('a"b')
        # content should not contain raw " between the > ... </span>:
        content = out.split(">", 1)[1].rsplit("<", 1)[0]
        assert '"' not in content
        assert "&quot;" in content

    def test_preserves_normal_name(self):
        out = badge("BBC Ukrainian")
        assert "BBC Ukrainian" in out
        assert 'class="article-source-badge"' in out
