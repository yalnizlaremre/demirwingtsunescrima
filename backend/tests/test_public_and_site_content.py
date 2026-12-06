import pytest

from app.models.user import UserRole
from tests.conftest import auth_headers, make_user, make_school


class TestPublicSchools:
    async def test_public_lists_only_active_schools(self, client, db_session):
        active = await make_school(db_session, name="Active School")
        inactive = await make_school(db_session, name="Inactive School")
        inactive.is_active = False
        await db_session.commit()

        resp = await client.get("/api/public/schools")
        assert resp.status_code == 200
        names = [s["name"] for s in resp.json()]
        assert "Active School" in names
        assert "Inactive School" not in names

    async def test_public_school_hides_internal_fields(self, client, db_session):
        school = await make_school(db_session, name="Private Fields School")
        school.email = "kisisel@example.com"
        await db_session.commit()

        resp = await client.get(f"/api/public/schools/{school.id}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["name"] == "Private Fields School"
        for field in ("email", "is_active", "created_at"):
            assert field not in body

    async def test_public_get_inactive_school_404(self, client, db_session):
        school = await make_school(db_session, name="Hidden School")
        school.is_active = False
        await db_session.commit()

        resp = await client.get(f"/api/public/schools/{school.id}")
        assert resp.status_code == 404


class TestPublicInstructors:
    async def test_only_featured_instructors_listed(self, client, db_session):
        featured = await make_user(db_session, role=UserRole.MANAGER.value)
        featured.is_featured_instructor = True
        not_featured = await make_user(db_session, role=UserRole.MANAGER.value)
        await db_session.commit()

        resp = await client.get("/api/public/instructors")
        assert resp.status_code == 200
        ids = [i["id"] for i in resp.json()["items"]]
        assert str(featured.id) in ids
        assert str(not_featured.id) not in ids


class TestPublicStats:
    async def test_stats_counts_active_schools_and_featured_instructors(self, client, db_session):
        active = await make_school(db_session, name="Active School")
        inactive = await make_school(db_session, name="Inactive School")
        inactive.is_active = False
        featured = await make_user(db_session, role=UserRole.MANAGER.value)
        featured.is_featured_instructor = True
        not_featured = await make_user(db_session, role=UserRole.MANAGER.value)
        await db_session.commit()

        resp = await client.get("/api/public/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["schools"] >= 1
        assert data["instructors"] >= 1
        assert "students" in data


class TestSiteContentAdmin:
    async def test_admin_creates_and_public_reads_content(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        resp = await client.post(
            "/api/site-content/",
            json={"slug": "anasayfa", "title": "Hoş Geldiniz", "body": "Metin"},
            headers=auth_headers(admin),
        )
        assert resp.status_code == 200

        public_resp = await client.get("/api/public/content/anasayfa")
        assert public_resp.status_code == 200
        assert public_resp.json()["items"][0]["title"] == "Hoş Geldiniz"

    async def test_duplicate_slug_allowed_and_ordered(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        first = await client.post(
            "/api/site-content/",
            json={"slug": "iletisim", "title": "T1"},
            headers=auth_headers(admin),
        )
        second = await client.post(
            "/api/site-content/",
            json={"slug": "iletisim", "title": "T2"},
            headers=auth_headers(admin),
        )
        assert first.status_code == 200
        assert second.status_code == 200

        public_resp = await client.get("/api/public/content/iletisim")
        assert public_resp.status_code == 200
        titles = [item["title"] for item in public_resp.json()["items"]]
        assert titles == ["T1", "T2"]

    async def test_move_changes_public_order(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        ids = []
        for title in ("A", "B", "C"):
            r = await client.post(
                "/api/site-content/", json={"slug": "sira", "title": title}, headers=auth_headers(admin)
            )
            ids.append(r.json()["id"])

        r = await client.post(f"/api/site-content/{ids[2]}/move?direction=up", headers=auth_headers(admin))
        assert r.status_code == 200
        titles = [i["title"] for i in (await client.get("/api/public/content/sira")).json()["items"]]
        assert titles == ["A", "C", "B"]

        # en ustteki bir daha yukari cikamaz, sira bozulmaz
        r = await client.post(f"/api/site-content/{ids[0]}/move?direction=up", headers=auth_headers(admin))
        assert r.status_code == 200
        titles = [i["title"] for i in (await client.get("/api/public/content/sira")).json()["items"]]
        assert titles == ["A", "C", "B"]

        bad = await client.post(f"/api/site-content/{ids[0]}/move?direction=left", headers=auth_headers(admin))
        assert bad.status_code == 400

    async def test_non_admin_cannot_create_content(self, client, db_session):
        manager = await make_user(db_session, role=UserRole.MANAGER.value)
        resp = await client.post(
            "/api/site-content/",
            json={"slug": "okullar", "title": "T"},
            headers=auth_headers(manager),
        )
        assert resp.status_code == 403

    async def test_unknown_slug_returns_empty_list(self, client, db_session):
        resp = await client.get("/api/public/content/does-not-exist")
        assert resp.status_code == 200
        assert resp.json()["items"] == []
