# DEKSTRA · Monolithic

Backend layanan administrasi desa: data penduduk, pengajuan surat, persetujuan,
dan pembuatan dokumen. Satu aplikasi Django, dengan Celery untuk pekerjaan di
latar belakang. Antarmukanya dijalankan terpisah melalui **DEKSTRA Web**.

![Django 6.0](https://img.shields.io/badge/Django-6.0-092E20?logo=django&logoColor=white)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-37814A?logo=celery&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

## ✨ Cakupan layanan

| Area | Fitur |
| --- | --- |
| Kependudukan | Wilayah RT/RW, kartu keluarga, penduduk, dan akun |
| Autentikasi | JWT, OTP, registrasi, verifikasi akun, dan reset password |
| Persuratan | Pengajuan, upload persyaratan, riwayat, dan unduh berkas |
| Persetujuan | Tahap RT → RW → admin → kepala desa |
| Dokumen | Template DOCX/XLSX, QR, dan konversi PDF lewat LibreOffice |
| Informasi | Profil, dashboard, notifikasi, dan Django Admin |

## 🧩 Arsitektur

```mermaid
flowchart LR
    Frontend[DEKSTRA Web] --> API[Django REST API]
    API --> DB[(PostgreSQL)]
    API --> Redis[(Redis)]
    Beat[Celery Beat] --> Redis
    Redis --> Worker[Celery Worker]
    Worker --> DB
    Worker --> Files[Dokumen dan media]
```

Python 3.12, Gunicorn, dan WhiteNoise berjalan di container aplikasi. PostgreSQL 17
menyimpan data, Redis 7 menjadi broker, dan worker menangani tugas asynchronous.

## 🚀 Menjalankan

Siapkan Docker Desktop dengan Linux containers dan Compose yang mendukung
`env_file.required`. Jalankan dari folder proyek:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Isi secret dan password database di `.env`, lalu:

```powershell
docker compose up -d --build
docker compose ps
```

Migrasi dan collectstatic dijalankan oleh service `migrate`. Setelah `web` healthy,
tersedia [health endpoint](http://localhost:8000/health/),
[Django Admin](http://localhost:8000/admin/), dan
[Swagger UI](http://localhost:8000/api/docs/).

## 📖 Dokumentasi API (Swagger)

| URL | Isi |
| --- | --- |
| [`/api/docs/`](http://localhost:8000/api/docs/) | Swagger UI untuk membaca dan mencoba endpoint |
| [`/api/redoc/`](http://localhost:8000/api/redoc/) | Tampilan baca ReDoc |
| [`/api/schema/`](http://localhost:8000/api/schema/) | File OpenAPI 3 (YAML; `?format=json` untuk JSON) |

Cara mencoba endpoint terlindungi:

1. `POST /auth/otp/request/login/` dengan NIK dan password. OTP muncul di respons
   selama `DJANGO_OTP_EXPOSE_IN_RESPONSE=true`.
2. `POST /auth/login/` dengan NIK, password, dan OTP, lalu salin nilai `access`.
3. Klik **Authorize**, tempel token tanpa awalan `Bearer`.

Docs aktif mengikuti `DJANGO_DEBUG`, dan bisa diatur sendiri lewat
`DJANGO_API_DOCS_ENABLED`. Di production bawaannya mati. Isi dokumentasi per
endpoint ada di `users/openapi.py`; logika `users/views.py` tidak diubah.

**Data demo lokal**, setelah migrasi berhasil:

```powershell
docker compose exec web python seed_dev.py
```

| Akun contoh | NIK | Password |
| --- | --- | --- |
| Admin | `1234567890123456` | `admin` |
| Warga pertama | `5234567890123456` | `admin` |

Login aplikasi juga memerlukan OTP. Seed membuat jenis surat, template, wilayah,
dan akun; pengulangan bisa mereset password, mengganti template, serta menambah KK.
Gunakan pada database percobaan.

Untuk frontend, isi `.env.local` di proyek DEKSTRA Web:

```dotenv
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_APP_URL=http://localhost:3000
```

Base URL backend tanpa tambahan `/api` atau akhiran `/`.

## 🔧 Referensi teknis

<details>
<summary>Environment dan service Docker</summary>

| Variabel | Fungsi |
| --- | --- |
| `DJANGO_SECRET_KEY` | Secret aplikasi |
| `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` | Debug dan host yang diizinkan |
| `DJANGO_OTP_EXPOSE_IN_RESPONSE` | OTP pada respons untuk development |
| `DJANGO_API_DOCS_ENABLED` | Swagger UI dan schema OpenAPI, bawaan mengikuti debug |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Konfigurasi database |
| `WEB_PORT` | Port browser, bawaan `8000` |
| `EMAIL_BACKEND` | Console atau SMTP backend |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Kredensial SMTP |

Contoh `.env` memakai console email backend. Stack berisi `db`, `redis`, `migrate`,
`web`, `worker`, dan `beat`. Web/worker menunggu job migrasi selesai.

</details>

<details>
<summary>Endpoint API dan peta kode</summary>

| Kebutuhan | Path |
| --- | --- |
| Login dan OTP | `/auth/login/`, `/auth/otp/request/login/` |
| Refresh dan registrasi | `/auth/refresh/`, `/auth/register/` |
| Reset password | `/auth/otp/request/reset-password/`, `/auth/otp/verify/reset-password/` |
| Wilayah | `/wilayah/rw/`, `/wilayah/rt/` |
| Pengajuan dan upload | `/pengajuan-surat/`, `/upload/berkas-surat/` |
| Verifikasi akun | `/pendaftaran-akun/list/`, `/verifikasi/pendaftaran-akun/<id>/` |
| Riwayat | `/riwayat-persetujuan/`, `/riwayat-pengajuan/` |
| Informasi pengguna | `/profil/`, `/dashboard/`, `/notifikasi/` |
| Dokumen | `/berkas/<token>` |

Endpoint terlindungi memakai `Authorization: Bearer <access_token>` sesuai izin.
Contoh payload dan respons tiap endpoint ada di [Swagger UI](http://localhost:8000/api/docs/);
validasinya ada di `users/serializers.py` dan `users/views.py`.

| Lokasi | Isi |
| --- | --- |
| `dekstra/` | Settings, URL utama, WSGI, dan Celery |
| `users/` | Model domain, API, tugas, migrasi, dan test |
| `template_surat/` | Template DOCX/XLSX |
| `deploy/` | Skrip Ubuntu dan konfigurasi Prometheus |

</details>

<details>
<summary>Pengujian, operasi harian, dan data</summary>

```powershell
docker compose exec web python manage.py check
docker compose exec web python manage.py test users
docker compose logs --tail=100 migrate web worker beat
```

Gunakan `docker compose stop` untuk menghentikan, `docker compose up -d` untuk
menyalakan kembali, atau `docker compose up -d --build` setelah perubahan kode.

Volume lokal: `postgres_data`, `redis_data`, `media_data`, dan `static_data`.
**`docker compose down -v` menghapus data volume.** Cadangkan database dan media
bersama. Mengubah password `.env` tidak mengganti akun pada volume PostgreSQL lama.

Health endpoint hanya memeriksa respons aplikasi. Test yang tersedia perlu
dilengkapi pemeriksaan alur OTP, persetujuan, frontend, dan hasil dokumen.

| Kendala | Periksa |
| --- | --- |
| Web belum siap | Log `migrate`, status database dan Redis |
| OTP tidak diterima | Backend email, kredensial, dan log worker |
| Dokumen tidak selesai | Worker, template, LibreOffice, dan volume media |
| Port/host bermasalah | `WEB_PORT`, URL frontend, `DJANGO_ALLOWED_HOSTS` |

</details>

<details>
<summary>Production, monitoring, dan load test</summary>

- **Production:** isi `.env.production` berdasarkan `.env.production.example`.
  Di Ubuntu, `bash deploy/ubuntu/deploy.sh` memakai `compose.production.yaml`.
  Skrip backup dan restore tersedia di folder yang sama.
- **Konfigurasi:** sesuaikan secret, password, domain, email, dan akses media;
  matikan debug/pemaparan OTP dan siapkan HTTPS.
- **Monitoring:** `compose.monitoring.yaml` menyediakan Prometheus, cAdvisor,
  dan Node Exporter dengan mount host Linux.
- **Load test:** `compose.loadtest.yaml` mengacu ke folder `loadtest/` yang belum
  tersedia pada salinan ini. Siapkan suite yang sesuai terlebih dahulu. Suite di
  proyek microservice perlu disesuaikan sebelum dipakai pada monolith.

Stack lokal dan production terpisah; data tidak otomatis berpindah antarstack.

</details>
