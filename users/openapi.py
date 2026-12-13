"""Dokumentasi OpenAPI (Swagger) untuk endpoint publik DEKSTRA.

View di ``views.py`` memakai ``APIView`` dan memanggil serializer di dalam method,
sehingga drf-spectacular tidak bisa menebak body request/response sendiri.
Modul ini melengkapinya tanpa mengubah logika view: setiap view diberi
``extend_schema`` di sini, lalu modul ini diimpor dari ``users/urls.py``.
"""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_field,
    extend_schema_view,
    inline_serializer,
)
from rest_framework import serializers
from rest_framework_simplejwt.views import TokenRefreshView

from . import views
from .models import Notifikasi
from .serializers import (
    BerkasPermohonanSerializer,
    BerkasSuratSerializer,
    DashboardSerializer,
    LoginOTPRequest,
    LoginSerializer,
    NotifikasiSerializer,
    OTPRequestSerializer,
    OTPSerializer,
    PendaftaranAkunDetailSerializer,
    PendaftaranAkunListSerializer,
    PengajuanSuratSerializer,
    PermohonanWargaSerializer,
    ProfileSerializer,
    RegisterSerializer,
    RiwayatPengajuanDetailSerializer,
    RiwayatPengajuanSerializer,
    RiwayatPersetujuanDetailSerializer,
    RiwayatPersetujuanItemSerializer,
    RiwayatPersetujuanListSerializer,
    RiwayatPersetujuanSerializer,
    VerifikasiPendaftaranSerializer,
    WilayahRTSerializer,
    WilayahRWSerializer,
)

HIDDEN_PATH_PREFIXES = ("/internal/", "/media/", "/admin/")


def exclude_non_public_paths(endpoints, **kwargs):
    """Preprocessing hook: sembunyikan endpoint internal, media, dan admin."""
    return [
        endpoint
        for endpoint in endpoints
        if not endpoint[0].startswith(HIDDEN_PATH_PREFIXES)
    ]


# ---------- Bentuk respons yang dipakai berulang ----------

PUBLIC = []  # security kosong: endpoint tidak butuh token

Pesan = inline_serializer("Pesan", {"message": serializers.CharField()})
Detail = inline_serializer("Detail", {"detail": serializers.CharField()})

ERR_400 = OpenApiResponse(description="Validasi gagal. Body berisi pesan per field.")
ERR_401 = OpenApiResponse(Detail, description="Token tidak dikirim, kedaluwarsa, atau tidak valid.")
ERR_404 = OpenApiResponse(description="Data tidak ditemukan.")

LoginResponse = inline_serializer(
    "LoginResponse",
    {
        "access": serializers.CharField(help_text="JWT untuk header Authorization: Bearer <access>."),
        "refresh": serializers.CharField(help_text="Dipakai di /auth/refresh/ untuk mendapat access baru."),
        "peran": serializers.IntegerField(help_text="1 Warga · 2 RT · 3 RW · 4 Kepala Desa · 5 Admin"),
        "nik": serializers.CharField(),
        "email": serializers.CharField(),
    },
)

OTPLoginResponse = inline_serializer(
    "OTPLoginResponse",
    {
        "message": serializers.CharField(),
        "otp": serializers.CharField(
            required=False,
            help_text="Hanya muncul jika DJANGO_OTP_EXPOSE_IN_RESPONSE aktif (development).",
        ),
    },
)

# ---------- Tipe untuk SerializerMethodField ----------
# Tanpa type hint, field berikut tampil sebagai string di Swagger padahal isinya objek.

JenisSuratRingkas = inline_serializer(
    "JenisSuratRingkas",
    {"kode": serializers.CharField(), "nama": serializers.CharField()},
)
PemohonRingkas = inline_serializer(
    "PemohonRingkas",
    {"nik": serializers.CharField(), "nama": serializers.CharField()},
)
TimelineItem = inline_serializer(
    "TimelineItem",
    {
        "status": serializers.CharField(),
        "timestamp": serializers.DateTimeField(),
        "description": serializers.CharField(),
        "actor": serializers.CharField(),
    },
    many=True,
)
UUID_NULLABLE = serializers.UUIDField(allow_null=True)
URL_NULLABLE = serializers.URLField(allow_null=True)
STR_NULLABLE = serializers.CharField(allow_null=True)
INT_NULLABLE = serializers.IntegerField(allow_null=True)


def _annotate(serializer_class, **fields):
    for method_name, field_type in fields.items():
        extend_schema_field(field_type)(getattr(serializer_class, method_name))


for _cls in (RiwayatPersetujuanListSerializer, RiwayatPersetujuanDetailSerializer):
    _annotate(_cls, get_jenis_surat=JenisSuratRingkas, get_pemohon=PemohonRingkas)
_annotate(RiwayatPersetujuanDetailSerializer, get_riwayat=RiwayatPersetujuanItemSerializer(many=True))
_annotate(BerkasPermohonanSerializer, get_file_url=URL_NULLABLE)
_annotate(RiwayatPengajuanSerializer, get_jenis_surat=JenisSuratRingkas, get_public_token=UUID_NULLABLE)
_annotate(
    RiwayatPengajuanDetailSerializer,
    get_jenis_surat=JenisSuratRingkas,
    get_riwayat=TimelineItem,
    get_dokumen_token=UUID_NULLABLE,
)
_annotate(PermohonanWargaSerializer, get_jenis_surat=JenisSuratRingkas)
_annotate(
    ProfileSerializer,
    get_nomor_kk=STR_NULLABLE,
    get_alamat=STR_NULLABLE,
    get_rt=INT_NULLABLE,
    get_rw=INT_NULLABLE,
)
_annotate(
    PendaftaranAkunDetailSerializer,
    get_rw=STR_NULLABLE,
    get_kk_file=URL_NULLABLE,
    get_ktp_file=URL_NULLABLE,
)
_annotate(RiwayatPersetujuanItemSerializer, get_actor=serializers.CharField(), get_status=serializers.CharField())
# NotifikasiSerializer membaca property model `judul` dan `pesan`.
for _prop in (Notifikasi.judul, Notifikasi.pesan):
    extend_schema_field(serializers.CharField())(_prop.fget)


ContohLoginAdmin = OpenApiExample(
    "Admin (seed_dev.py)",
    value={"nik": "1234567890123456", "password": "admin"},
    request_only=True,
)


# ---------- Auth ----------

extend_schema_view(
    post=extend_schema(
        tags=["Auth"],
        summary="1. Minta OTP login",
        description=(
            "Memeriksa NIK/email dan password, lalu mengirim OTP ke email. "
            "Isi salah satu dari `nik` atau `email`."
        ),
        request=LoginOTPRequest,
        responses={200: OTPLoginResponse, 400: ERR_400},
        examples=[ContohLoginAdmin],
        auth=PUBLIC,
    )
)(views.LoginOTPRequestJWTView)

extend_schema_view(
    post=extend_schema(
        tags=["Auth"],
        summary="2. Login dengan OTP",
        description="Menukar NIK/email, password, dan OTP dengan pasangan token JWT.",
        request=LoginSerializer,
        responses={200: LoginResponse, 400: ERR_400},
        examples=[
            OpenApiExample(
                "Admin (seed_dev.py)",
                value={"nik": "1234567890123456", "password": "admin", "otp": "123456"},
                request_only=True,
            )
        ],
        auth=PUBLIC,
    )
)(views.LoginJWTView)

extend_schema_view(
    post=extend_schema(
        tags=["Auth"],
        summary="Perbarui access token",
        description="Refresh token dirotasi: simpan nilai `refresh` baru dari respons.",
        auth=PUBLIC,
    )
)(TokenRefreshView)

extend_schema_view(
    post=extend_schema(
        tags=["Auth"],
        summary="Minta OTP reset password",
        request=OTPRequestSerializer,
        responses={200: Pesan, 400: ERR_400},
        auth=PUBLIC,
    )
)(views.OTPRequestJWTView)

extend_schema_view(
    post=extend_schema(
        tags=["Auth"],
        summary="Verifikasi OTP dan ganti password",
        request=OTPSerializer,
        responses={200: Pesan, 400: ERR_400},
        auth=PUBLIC,
    )
)(views.OTPJWTView)


# ---------- Wilayah ----------

extend_schema_view(
    get=extend_schema(
        tags=["Wilayah"],
        summary="Daftar RW",
        responses={200: WilayahRWSerializer(many=True)},
        auth=PUBLIC,
    )
)(views.WilayahRWListView)

extend_schema_view(
    get=extend_schema(
        tags=["Wilayah"],
        summary="Daftar RT dalam satu RW",
        parameters=[
            OpenApiParameter("rw", OpenApiTypes.INT, required=True, description="Kode RW, misalnya 1."),
        ],
        responses={200: WilayahRTSerializer(many=True), 400: ERR_400, 404: ERR_404},
        auth=PUBLIC,
    )
)(views.WilayahRTListView)


# ---------- Registrasi & Verifikasi ----------

extend_schema_view(
    post=extend_schema(
        tags=["Registrasi & Verifikasi"],
        summary="Registrasi akun warga",
        description=(
            "Dikirim sebagai `multipart/form-data` karena menyertakan foto KK dan KTP. "
            "Pendaftaran berstatus Ditinjau sampai Admin memverifikasinya."
        ),
        request={"multipart/form-data": RegisterSerializer},
        responses={
            201: inline_serializer(
                "RegisterResponse",
                {"id": serializers.IntegerField(), "nik": serializers.CharField()},
            ),
            400: ERR_400,
        },
        auth=PUBLIC,
    )
)(views.RegisterJWTView)

extend_schema_view(
    get=extend_schema(
        tags=["Registrasi & Verifikasi"],
        summary="Daftar pendaftaran akun (Admin)",
        description="Tanpa parameter `status`, hanya pendaftaran yang masih Ditinjau yang ditampilkan.",
        parameters=[
            OpenApiParameter(
                "status",
                OpenApiTypes.INT,
                enum=[1, 2, 3],
                description="1 Ditinjau · 2 Ditolak · 3 Disetujui",
            ),
            OpenApiParameter("page", OpenApiTypes.INT),
            OpenApiParameter("page_size", OpenApiTypes.INT, description="Maksimal 100."),
        ],
        responses={
            200: inline_serializer(
                "PendaftaranAkunPage",
                {
                    "count": serializers.IntegerField(),
                    "next": serializers.URLField(allow_null=True),
                    "previous": serializers.URLField(allow_null=True),
                    "results": PendaftaranAkunListSerializer(many=True),
                },
            ),
            401: ERR_401,
        },
    )
)(views.PendaftaranAkunListView)

extend_schema_view(
    get=extend_schema(
        tags=["Registrasi & Verifikasi"],
        summary="Detail pendaftaran akun (Admin)",
        responses={200: PendaftaranAkunDetailSerializer, 401: ERR_401, 404: ERR_404},
    )
)(views.PendaftaranAkunDetailView)

extend_schema_view(
    post=extend_schema(
        tags=["Registrasi & Verifikasi"],
        summary="Setujui atau tolak pendaftaran (Admin)",
        description="`aksi` 1 menyetujui; nilai lain menolak. Pendaftaran yang sudah diputuskan tidak berubah lagi.",
        request=VerifikasiPendaftaranSerializer,
        responses={200: Pesan, 400: ERR_400, 401: ERR_401, 404: ERR_404},
        examples=[OpenApiExample("Setujui", value={"aksi": 1}, request_only=True)],
    )
)(views.VerifikasiPendaftaranAkunListView)


# ---------- Pengajuan Surat ----------

extend_schema_view(
    get=extend_schema(
        tags=["Pengajuan Surat"],
        summary="Daftar pengajuan milik warga yang login",
        responses={200: PermohonanWargaSerializer(many=True), 401: ERR_401},
    ),
    post=extend_schema(
        tags=["Pengajuan Surat"],
        summary="Ajukan surat",
        description=(
            "`jenis_surat` berisi kode template, misalnya `A01` (Surat Keterangan Usaha) "
            "sampai `B11`. `data` berisi isian formulir surat tersebut. "
            "Respons berisi `nomor_permohonan` untuk upload berkas dan melacak status."
        ),
        request=PengajuanSuratSerializer,
        responses={201: PengajuanSuratSerializer, 400: ERR_400, 401: ERR_401},
        examples=[
            OpenApiExample(
                "Surat Keterangan Usaha (A01)",
                value={
                    "jenis_surat": "A01",
                    "data": {
                        "nik": "5234567890123456",
                        "nama_lengkap": "Warga Contoh",
                        "tempat_lahir": "Bandung",
                        "tanggal_lahir": "1990-01-01",
                        "jenis_kelamin": "Laki-laki",
                        "agama": "Islam",
                        "pekerjaan": "Wiraswasta",
                        "no_hp": "081234567890",
                        "alamat": "Jl. Melati No. 1",
                        "nama_usaha": "Warung Sembako Berkah",
                        "jenis_usaha": "Perdagangan",
                        "tujuan_pengajuan": "Pengajuan kredit usaha",
                    },
                },
                request_only=True,
            )
        ],
    ),
)(views.PengajuanSuratJWTView)

extend_schema_view(
    post=extend_schema(
        tags=["Pengajuan Surat"],
        summary="Upload berkas persyaratan",
        description="Satu file per request. Kirim sebagai `multipart/form-data`.",
        request={"multipart/form-data": BerkasSuratSerializer},
        responses={
            201: inline_serializer(
                "BerkasSuratResponse",
                {"id": serializers.IntegerField(), "diunggah_at": serializers.DateTimeField()},
            ),
            400: ERR_400,
            401: ERR_401,
        },
    )
)(views.BerkasSuratJWTView)


# ---------- Persetujuan ----------

extend_schema_view(
    get=extend_schema(
        tags=["Persetujuan"],
        summary="Antrean persetujuan sesuai peran",
        description=(
            "Isi antrean bergantung pada peran di token: RT melihat warga RT-nya, RW melihat "
            "RW-nya, Admin dan Kepala Desa melihat seluruh desa. Peran Warga mendapat 204."
        ),
        responses={
            200: RiwayatPersetujuanListSerializer(many=True),
            204: OpenApiResponse(description="Peran tidak memiliki antrean persetujuan."),
            401: ERR_401,
        },
    )
)(views.RiwayatPersetujuanListJWTView)

extend_schema_view(
    get=extend_schema(
        tags=["Persetujuan"],
        summary="Detail pengajuan untuk diperiksa",
        responses={200: RiwayatPersetujuanDetailSerializer, 401: ERR_401, 404: ERR_404},
    )
)(views.RiwayatPersetujuanDetailJWTView)

extend_schema_view(
    post=extend_schema(
        tags=["Persetujuan"],
        summary="Catat keputusan persetujuan",
        description="`aksi`: 2 Setuju · 3 Tolak. `catatan` opsional, berguna saat menolak.",
        request=RiwayatPersetujuanSerializer,
        responses={201: RiwayatPersetujuanSerializer, 400: ERR_400, 401: ERR_401},
        examples=[
            OpenApiExample(
                "Setujui",
                value={"nomor_permohonan": "2026/12/A01/1", "aksi": 2, "catatan": "Data lengkap"},
                request_only=True,
            )
        ],
    )
)(views.RiwayatPersetujuanJWTView)


# ---------- Riwayat & Dokumen ----------

extend_schema_view(
    get=extend_schema(
        tags=["Riwayat & Dokumen"],
        summary="Riwayat pengajuan warga",
        responses={200: RiwayatPengajuanSerializer(many=True), 401: ERR_401},
    )
)(views.RiwayatPengajuanWargaView)

extend_schema_view(
    get=extend_schema(
        tags=["Riwayat & Dokumen"],
        summary="Timeline satu pengajuan",
        description=(
            "`nomor_permohonan` berformat `YYYY/MM/KODE/ID` (mengandung garis miring), misalnya "
            "`2026/12/A01/1`. Setelah disetujui Kepala Desa dan dokumen selesai dibuat worker, "
            "`dokumen_token` terisi dan bisa dipakai di `/berkas/{token}`."
        ),
        parameters=[
            OpenApiParameter("nomor_permohonan", OpenApiTypes.STR, OpenApiParameter.PATH),
        ],
        responses={200: RiwayatPengajuanDetailSerializer, 401: ERR_401, 404: ERR_404},
    )
)(views.RiwayatPengajuanDetailView)

extend_schema_view(
    get=extend_schema(
        tags=["Riwayat & Dokumen"],
        summary="Unduh dokumen final",
        description="Tanpa token JWT: akses dijaga oleh token UUID acak milik dokumen.",
        responses={
            (200, "application/octet-stream"): OpenApiResponse(OpenApiTypes.BINARY, description="File dokumen."),
            404: OpenApiResponse(Detail, description="Dokumen belum tersedia."),
        },
        auth=PUBLIC,
    )
)(views.DownloadBerkasView)


# ---------- Profil & Dashboard ----------

extend_schema_view(
    get=extend_schema(
        tags=["Profil & Dashboard"],
        summary="Profil pengguna yang login",
        responses={200: ProfileSerializer, 401: ERR_401},
    )
)(views.ProfileView)

extend_schema_view(
    get=extend_schema(
        tags=["Profil & Dashboard"],
        summary="Ringkasan dashboard sesuai peran",
        description="Isi `isi_cards` dan `progress` berbeda untuk RT, RW, Admin, dan Kepala Desa.",
        responses={
            200: DashboardSerializer,
            401: ERR_401,
            403: OpenApiResponse(Detail, description="Peran Warga tidak memiliki dashboard."),
        },
    )
)(views.DashboardView)


# ---------- Notifikasi ----------

extend_schema_view(
    get=extend_schema(
        tags=["Notifikasi"],
        summary="Daftar notifikasi",
        responses={200: NotifikasiSerializer(many=True), 401: ERR_401},
    )
)(views.NotifikasiListView)

extend_schema_view(
    post=extend_schema(
        tags=["Notifikasi"],
        summary="Tandai notifikasi sudah dibaca",
        request=None,
        responses={200: Pesan, 401: ERR_401, 404: ERR_404},
    )
)(views.NotifikasiTandaiDibacaView)
