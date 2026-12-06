import os
import pytest
from unittest.mock import patch

from app.config import settings
from app.models.user import UserRole
from app.models.media import Media

from tests.conftest import make_user, auth_headers, make_school, make_school_manager, make_student

pytestmark = pytest.mark.asyncio

# 1x1 transparent PNG
TINY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108020000009077"
    "53de0000000c4944415408d763f8ffff3f0005fe02fea1399ff90000000049454e44ae426082"
)


class TestMediaUploadPermissions:
    async def test_member_cannot_upload_file(self, client, db_session):
        member = await make_user(db_session, role=UserRole.MEMBER.value)
        resp = await client.post(
            "/api/media/upload",
            files={"file": ("test.png", TINY_PNG, "image/png")},
            headers=auth_headers(member),
        )
        assert resp.status_code == 403

    async def test_member_cannot_import_youtube(self, client, db_session):
        member = await make_user(db_session, role=UserRole.MEMBER.value)
        resp = await client.post(
            "/api/media/youtube",
            json={"youtube_url": "https://youtu.be/dQw4w9WgXcQ"},
            headers=auth_headers(member),
        )
        assert resp.status_code == 403

    async def test_member_cannot_upload_avatar(self, client, db_session):
        member = await make_user(db_session, role=UserRole.MEMBER.value)
        resp = await client.post(
            "/api/students/my-profile/avatar",
            files={"file": ("avatar.png", TINY_PNG, "image/png")},
            headers=auth_headers(member),
        )
        assert resp.status_code == 403

    async def test_user_cannot_upload_file(self, client, db_session):
        user = await make_user(db_session, role=UserRole.USER.value)
        resp = await client.post(
            "/api/media/upload",
            files={"file": ("test.png", TINY_PNG, "image/png")},
            headers=auth_headers(user),
        )
        assert resp.status_code == 403

    async def test_user_can_upload_avatar(self, client, db_session):
        user = await make_user(db_session, role=UserRole.USER.value)
        resp = await client.post(
            "/api/students/my-profile/avatar",
            files={"file": ("avatar.png", TINY_PNG, "image/png")},
            headers=auth_headers(user),
        )
        assert resp.status_code == 200
        avatar_url = resp.json()["avatar_url"]
        file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(avatar_url))
        if os.path.exists(file_path):
            os.remove(file_path)

    async def test_manager_without_flag_cannot_upload_file(self, client, db_session):
        manager = await make_user(db_session, role=UserRole.MANAGER.value)
        resp = await client.post(
            "/api/media/upload",
            files={"file": ("test.png", TINY_PNG, "image/png")},
            headers=auth_headers(manager),
        )
        assert resp.status_code == 403

    async def test_admin_can_upload_file(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        resp = await client.post(
            "/api/media/upload",
            files={"file": ("test.png", TINY_PNG, "image/png")},
            headers=auth_headers(admin),
        )
        assert resp.status_code == 200
        assert resp.json()["is_public"] is False
        file_url = resp.json()["file_url"]
        file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(file_url))
        if os.path.exists(file_path):
            os.remove(file_path)


class TestMediaIsPublic:
    async def test_upload_with_is_public_flag(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        resp = await client.post(
            "/api/media/upload?is_public=true",
            files={"file": ("test.png", TINY_PNG, "image/png")},
            headers=auth_headers(admin),
        )
        assert resp.status_code == 200
        assert resp.json()["is_public"] is True
        file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(resp.json()["file_url"]))
        if os.path.exists(file_path):
            os.remove(file_path)

    async def test_public_media_list_only_returns_public_items(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        public_resp = await client.post(
            "/api/media/upload?is_public=true",
            files={"file": ("public.png", TINY_PNG, "image/png")},
            headers=auth_headers(admin),
        )
        private_resp = await client.post(
            "/api/media/upload",
            files={"file": ("private.png", TINY_PNG, "image/png")},
            headers=auth_headers(admin),
        )

        resp = await client.get("/api/public/media")
        assert resp.status_code == 200
        ids = [m["id"] for m in resp.json()]
        assert public_resp.json()["id"] in ids
        assert private_resp.json()["id"] not in ids

        for r in (public_resp, private_resp):
            file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(r.json()["file_url"]))
            if os.path.exists(file_path):
                os.remove(file_path)

    async def test_manager_without_upload_rights_cannot_toggle_public(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        manager = await make_user(db_session, role=UserRole.MANAGER.value)
        upload_resp = await client.post(
            "/api/media/upload",
            files={"file": ("test.png", TINY_PNG, "image/png")},
            headers=auth_headers(admin),
        )
        media_id = upload_resp.json()["id"]

        resp = await client.patch(
            f"/api/media/{media_id}",
            json={"is_public": True},
            headers=auth_headers(manager),
        )
        assert resp.status_code == 403

        file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(upload_resp.json()["file_url"]))
        if os.path.exists(file_path):
            os.remove(file_path)

    async def test_admin_can_toggle_public(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        upload_resp = await client.post(
            "/api/media/upload",
            files={"file": ("test.png", TINY_PNG, "image/png")},
            headers=auth_headers(admin),
        )
        media_id = upload_resp.json()["id"]

        resp = await client.patch(
            f"/api/media/{media_id}",
            json={"is_public": True},
            headers=auth_headers(admin),
        )
        assert resp.status_code == 200
        assert resp.json()["is_public"] is True

        file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(upload_resp.json()["file_url"]))
        if os.path.exists(file_path):
            os.remove(file_path)

    async def test_manager_with_upload_rights_cannot_publish(self, client, db_session):
        manager = await make_user(db_session, role=UserRole.MANAGER.value)
        manager.can_upload_media = True
        await db_session.commit()

        resp = await client.post(
            "/api/media/upload?is_public=true",
            files={"file": ("m.png", TINY_PNG, "image/png")},
            headers=auth_headers(manager),
        )
        assert resp.status_code == 200
        assert resp.json()["is_public"] is False  # yayinlama istegi yok sayilir

        patch = await client.patch(
            f"/api/media/{resp.json()['id']}", json={"is_public": True}, headers=auth_headers(manager)
        )
        assert patch.status_code == 403
        # yayindan kaldirma serbest
        unpublish = await client.patch(
            f"/api/media/{resp.json()['id']}", json={"is_public": False}, headers=auth_headers(manager)
        )
        assert unpublish.status_code == 200

        file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(resp.json()["file_url"]))
        if os.path.exists(file_path):
            os.remove(file_path)

    async def test_public_school_gallery_hides_unpublished(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        school = await make_school(db_session, name="Galeri Okulu")
        private = await client.post(
            f"/api/media/upload?school_id={school.id}",
            files={"file": ("p.png", TINY_PNG, "image/png")},
            headers=auth_headers(admin),
        )
        public = await client.post(
            f"/api/media/upload?school_id={school.id}&is_public=true",
            files={"file": ("q.png", TINY_PNG, "image/png")},
            headers=auth_headers(admin),
        )
        resp = await client.get(f"/api/public/schools/{school.id}")
        ids = [m["id"] for m in resp.json()["media"]]
        assert public.json()["id"] in ids
        assert private.json()["id"] not in ids

        for r in (private, public):
            file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(r.json()["file_url"]))
            if os.path.exists(file_path):
                os.remove(file_path)


class TestVideoTranscode:
    async def test_video_without_ffmpeg_keeps_original_format(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        with patch("app.routers.media.shutil.which", return_value=None):
            resp = await client.post(
                "/api/media/upload",
                files={"file": ("clip.mov", b"fake-quicktime-bytes", "video/quicktime")},
                headers=auth_headers(admin),
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["media_type"] == "VIDEO"
        assert data["file_url"].endswith(".mov")

        file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(data["file_url"]))
        if os.path.exists(file_path):
            os.remove(file_path)

    async def test_video_is_transcoded_to_mp4_when_ffmpeg_available(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)

        def fake_ffmpeg_run(cmd, **kwargs):
            dst_path = cmd[-1]
            with open(dst_path, "wb") as f:
                f.write(b"fake-mp4-bytes")

        with patch("app.routers.media.shutil.which", return_value="/usr/bin/ffmpeg"), \
             patch("app.routers.media.subprocess.run", side_effect=fake_ffmpeg_run):
            resp = await client.post(
                "/api/media/upload",
                files={"file": ("clip.mov", b"fake-quicktime-bytes", "video/quicktime")},
                headers=auth_headers(admin),
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["media_type"] == "VIDEO"
        assert data["file_url"].endswith(".mp4")

        file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(data["file_url"]))
        assert os.path.exists(file_path)
        os.remove(file_path)

    async def test_video_upload_falls_back_to_original_when_ffmpeg_fails(self, client, db_session):
        admin = await make_user(db_session, role=UserRole.ADMIN.value)

        with patch("app.routers.media.shutil.which", return_value="/usr/bin/ffmpeg"), \
             patch("app.routers.media.subprocess.run", side_effect=RuntimeError("boom")):
            resp = await client.post(
                "/api/media/upload",
                files={"file": ("clip.mov", b"fake-quicktime-bytes", "video/quicktime")},
                headers=auth_headers(admin),
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["file_url"].endswith(".mov")

        file_path = os.path.join(settings.UPLOAD_DIR, os.path.basename(data["file_url"]))
        if os.path.exists(file_path):
            os.remove(file_path)


class TestMediaListVisibility:
    """Regression: GET /media had no visibility scoping at all - any authenticated
    user (including a MEMBER with no school) could list every school's private
    (is_public=False) media by just calling the endpoint."""

    async def _make_media(self, db_session, school_id, is_public):
        m = Media(
            media_type="IMAGE",
            filename="x.jpg",
            original_filename="x.jpg",
            file_url="/uploads/x.jpg",
            file_size=1,
            mime_type="image/jpeg",
            is_public=is_public,
            school_id=school_id,
        )
        db_session.add(m)
        await db_session.commit()
        await db_session.refresh(m)
        return m

    async def test_member_only_sees_public_and_schoolless_media(self, client, db_session):
        school = await make_school(db_session)
        public_general = await self._make_media(db_session, None, True)
        private_school = await self._make_media(db_session, school.id, False)
        public_school = await self._make_media(db_session, school.id, True)

        member = await make_user(db_session, role=UserRole.MEMBER.value)
        resp = await client.get("/api/media/", headers=auth_headers(member))
        assert resp.status_code == 200
        ids = {m["id"] for m in resp.json()}
        assert str(public_general.id) in ids
        assert str(public_school.id) in ids
        assert str(private_school.id) not in ids

    async def test_student_sees_own_school_private_media_but_not_other_schools(self, client, db_session):
        own_school = await make_school(db_session, name="Own School")
        other_school = await make_school(db_session, name="Other School")
        own_private = await self._make_media(db_session, own_school.id, False)
        other_private = await self._make_media(db_session, other_school.id, False)

        user = await make_user(db_session, role=UserRole.USER.value)
        await make_student(db_session, own_school, user=user)

        resp = await client.get("/api/media/", headers=auth_headers(user))
        assert resp.status_code == 200
        ids = {m["id"] for m in resp.json()}
        assert str(own_private.id) in ids
        assert str(other_private.id) not in ids

    async def test_manager_sees_own_school_private_media_but_not_other_schools(self, client, db_session):
        own_school = await make_school(db_session, name="Own School")
        other_school = await make_school(db_session, name="Other School")
        own_private = await self._make_media(db_session, own_school.id, False)
        other_private = await self._make_media(db_session, other_school.id, False)

        manager = await make_user(db_session, role=UserRole.MANAGER.value)
        await make_school_manager(db_session, own_school, manager)

        resp = await client.get("/api/media/", headers=auth_headers(manager))
        assert resp.status_code == 200
        ids = {m["id"] for m in resp.json()}
        assert str(own_private.id) in ids
        assert str(other_private.id) not in ids

    async def test_admin_sees_everything(self, client, db_session):
        school = await make_school(db_session)
        private_school = await self._make_media(db_session, school.id, False)

        admin = await make_user(db_session, role=UserRole.ADMIN.value)
        resp = await client.get("/api/media/", headers=auth_headers(admin))
        assert resp.status_code == 200
        ids = {m["id"] for m in resp.json()}
        assert str(private_school.id) in ids
