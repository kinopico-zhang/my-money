"""搜索接口测试 (1.16.0 远端口径): 以库为准, 五字段语义 + 日期范围 +
跨用户可见 + 鉴权门。钉住 2026-12-01 生产实报场景: 甲记的账, 乙没有
任何本地状态, 搜索也必须搜得到。"""
from tests.bookkeeping_sync_helpers import _entry, _sync, _user

_SEARCH = "/bookkeeping/api/search"


def _search(client, q, **params):
    """打搜索接口的便捷封装 (from/to 必给, 字段缺省 all)。"""
    payload = {"q": q, "from": params.pop("frm", "2026-01-01"),
               "to": params.pop("to", "2026-12-31"), **params}
    return client.get(_SEARCH, params=payload)


def _ids(resp):
    """响应里的行 id 集合。"""
    return {e["id"] for e in resp.json()["entries"]}


def test_search_requires_login(client):
    """未登录: 401。"""
    r = client.get(_SEARCH, params={"q": "x", "from": "2026-01-01",
                                    "to": "2026-12-31"})
    assert r.status_code == 401


def test_search_finds_other_users_entry_without_local_state(auth, usersdb, bkdb):
    """生产实报场景 (2026-12-01): 甲上传的账, 乙搜索必中 ——
    远端口径不依赖搜索者本地副本的任何状态。"""
    jia, _ = _user(usersdb, "记账人甲")
    _sync(jia, [_entry("aaaa1111", "2026-12-01T08:00:00Z", date="2026-12-01",
                       category="公积金", note="", amount=8160.0)])
    r = _search(auth, "公积金", frm="2026-11-01", to="2026-12-31")
    assert r.status_code == 200
    hits = [e for e in r.json()["entries"] if e["category"] == "公积金"]
    assert hits and hits[0]["id"] == "aaaa1111"
    assert hits[0]["created_by_name"] == "记账人甲"


def test_search_field_semantics(auth, usersdb, bkdb):
    """五字段口径: 类别/备注/标签/金额各搜各的, 全部匹配全中。"""
    jia, _ = _user(usersdb, "记账人甲")
    _sync(jia, [
        _entry("aaaa1111", "2026-09-01T08:00:00Z", date="2026-09-01", category="工资",
               note="年底双薪", tags=["奖金", "年终"], amount=100.0),
        _entry("bbbb2222", "2026-09-02T08:00:00Z", category="餐饮",
               note="火锅", amount=88.5),
    ])
    assert _ids(_search(auth, "工资", field="cat")) == {"aaaa1111"}
    assert _ids(_search(auth, "火锅", field="note")) == {"bbbb2222"}
    assert _ids(_search(auth, "年终", field="tag")) == {"aaaa1111"}
    assert _ids(_search(auth, "88.5", field="amt")) == {"bbbb2222"}
    assert _ids(_search(auth, "88")) == {"bbbb2222"}       # 全部匹配走金额字面
    assert _ids(_search(auth, "餐", field="note")) == set()


def test_search_case_insensitive_and_cjk(auth, usersdb, bkdb):
    """大小写不敏感 (ASCII); 中文子串直命中。"""
    jia, _ = _user(usersdb, "记账人甲")
    _sync(jia, [_entry("aaaa1111", "2026-09-01T08:00:00Z", date="2026-09-01",
                       category="餐饮", note="Starbucks coffee")])
    assert _ids(_search(auth, "starbucks")) == {"aaaa1111"}
    assert _ids(_search(auth, "COFFEE")) == {"aaaa1111"}
    assert _ids(_search(auth, "餐饮")) == {"aaaa1111"}


def test_search_date_range_excludes_outside(auth, usersdb, bkdb):
    """日期范围含两端, 范围外不命中。"""
    jia, _ = _user(usersdb, "记账人甲")
    _sync(jia, [
        _entry("aaaa1111", "2026-09-01T08:00:00Z", date="2026-09-01", note="范围内"),
        _entry("bbbb2222", "2026-10-01T08:00:00Z", date="2026-10-01", note="范围外"),
    ])
    r = _search(auth, "范围", frm="2026-08-01", to="2026-09-30")
    assert {e["id"] for e in r.json()["entries"]} == {"aaaa1111"}


def test_search_skips_deleted(auth, usersdb, bkdb):
    """墓碑行不参与搜索。"""
    jia, _ = _user(usersdb, "记账人甲")
    _sync(jia, [_entry("aaaa1111", "2026-09-01T08:00:00Z", note="活着的账")])
    _sync(jia, [_entry("bbbb2222", "2026-09-02T08:00:00Z", note="删了的账",
                       deleted=True)])
    r = _search(auth, "的")
    assert {e["id"] for e in r.json()["entries"]} == {"aaaa1111"}


def test_search_validation(auth):
    """字段/日期不合法 400; 空关键字返回空。"""
    assert _search(auth, "x", field="nope").status_code == 400
    r = auth.get(_SEARCH, params={"q": "x", "from": "2026/01/01",
                                  "to": "2026-12-31"})
    assert r.status_code == 400
    r = _search(auth, "   ")
    assert r.status_code == 200 and r.json()["entries"] == []
