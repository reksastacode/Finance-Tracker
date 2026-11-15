# DOKUMENTASI PROYEK & PERJALANAN PENGEMBANGAN
## Personal Finance Tracker - "Keuangan Mandiri"

> **Mata Kuliah**: Pemrograman Visual  
> **Teknologi**: Python 3.13 | PySide6 (Qt for Python) | SQLite 3 (WAL Mode)  
> **Pola Arsitektur**: Model-View-ViewModel (MVVM) & Event-Driven Concurrency  

---

## 1. Gambaran Umum Proyek

**Keuangan Mandiri** adalah aplikasi desktop modern yang dirancang untuk mengelola dan memantau keuangan pribadi secara komprehensif, efisien, dan andal. Dibangun menggunakan framework **PySide6** (Qt for Python), aplikasi ini mengimplementasikan antarmuka grafis yang bersih (*aesthetic sage-pastel palette*), responsif, serta mematuhi prinsip rekayasa perangkat lunak modern seperti pemisahan tanggung jawab (*separation of concerns*), pemrosesan asinkron latar belakang, dan persistensi data relasional lokal yang kuat.

### Tujuan Utama:
1. Memberikan alat bantu pencatatan transaksi (pemasukan, pengeluaran, tabungan target) secara visual, cepat, dan intuitif.
2. Menyajikan analitik visual real-time melalui grafik dinamis dan kalender aktivitas harian.
3. Mendemonstrasikan implementasi operasi data **CRUD (Create, Read, Update, Delete)** pada komponen antarmuka grafis utama: **Grid**, **Table**, dan **Form Input Visual**.
4. Menjamin keandalan data melalui **Data Persistence** lokal menggunakan SQLite tanpa lag atau pembekuan antarmuka (*zero UI freeze*).

---

## 2. Arsitektur Sistem & Desain Perangkat Lunak

Aplikasi ini dibangun di atas pondasi arsitektur **MVVM (Model-View-ViewModel)** dengan dukungan mekanisme komunikasi reaktif:

```
┌─────────────────────────────────────────────────────────────┐
│                       VIEW (GUI LAYER)                      │
│   - MainWindow, DashboardView, HistoryView, CategoryView    │
│   - Custom QPainter Canvas (Chart), Custom Calendar Grid    │
└──────────────────────────────▲──────────────────────────────┘
                               │ Signals & Slots (Qt)
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                    VIEWMODEL (LOGIC LAYER)                  │
│   - DashboardViewModel, HistoryViewModel, CategoryViewModel │
│   - Background Thread Workers (FilterTransactionsWorker)    │
└──────────────────────────────▲──────────────────────────────┘
                               │ State / Event Notifications
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                     MODEL & DATASTORE                       │
│   - Data Models (Transaction, Category, Target)             │
│   - InMemoryDataStore (Write-Through Cache Layer)           │
│   - EventBus (Decoupled Global Notifications)               │
└──────────────────────────────▲──────────────────────────────┘
                               │ Write-Through / Direct Query
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                 PERSISTENCE LAYER (SQLITE 3)                │
│   - DatabaseManager (WAL Mode, Connection Pool)             │
│   - Schema: transactions, categories, targets, allocations  │
│   - SQL Triggers for Automatic Audit Trails (updated_at)    │
└─────────────────────────────────────────────────────────────┘
```

### 1. Model-View-ViewModel (MVVM)
* **View (`src/views/`)**: Bertanggung jawab murni atas tata letak dan visualisasi (deklarasi widget, styling QSS, animasi toast, dan rendering kanvas). View tidak pernah melakukan komputasi keuangan langsung.
* **ViewModel (`src/viewmodels/`)**: Menjembatani View dan Model. Mengelola status UI (*state*), memformat data numerik ke representasi mata uang, serta memicu komputasi latar belakang via PySide6 Signals and Slots.
* **Model (`src/database/models.py`)**: Struktur data murni (*dataclass*) yang merepresentasikan entitas bisnis secara independen dari framework UI.

### 2. Komunikasi Reaktif & Event Bus (`src/core/event_bus.py`)
Menggunakan pattern *Publish-Subscribe* untuk memastikan sinkronisasi data antar modul tanpa kopling erat (*tight coupling*). Saat transaksi baru ditambahkan di form input, event `transaction_added` dipancarkan sehingga Dashboard, Riwayat, dan Target langsung diperbarui secara otomatis.

### 3. Arsitektur Konkurensi & Multi-Threading (`src/core/workers.py`)
Untuk mencegah antarmuka membeku saat memproses ribuan data:
* Pemfilteran kompleks, pencarian, dan kalkulasi saldo berjalan (*running balance*) didelegasikan ke **`FilterTransactionsWorker`** yang berjalan di thread terpisah (`QThread`).
* Thread pekerja hanya memproses struktur data murni Python (tidak pernah menyentuh QWidget) untuk menjaga keamanan thread (*thread safety*) dan menjaga kesimetrisan ikon SVG antarmuka.

---

## 3. Struktur Direktori Proyek

```text
projectPemVis/
├── data/
│   ├── keuangan_mandiri.db          # Berkas database relasional lokal SQLite 3
│   ├── config.json                  # Preferensi UI dan storage
│   ├── attachments/                 # Lampiran struk terenkripsi
│   ├── backups/                     # Backup terenkripsi .kmbak
│   ├── cache/                       # Cache turunan terenkripsi dengan TTL
│   └── secrets/                     # Kunci Fernet, dibungkus Windows DPAPI
├── src/
│   ├── core/                        # Core utilities, konstanta, & pekerja thread
│   │   ├── assets.py                # Rendering ikon SVG simetris dan helper warna
│   │   ├── constants.py             # Definisi AppColors, font, dan enum transaksi
│   │   ├── event_bus.py             # Global EventBus berbasis Qt Signal
│   │   ├── mock_data.py             # DataStore dengan sinkronisasi write-through ke SQLite
│   │   ├── utils.py                 # Format mata uang Rupiah dan penanggalan lokal
│   │   └── workers.py               # Background workers (QThread & QRunnable)
│   ├── database/                    # Lapisan persistensi SQLite
│   │   ├── __init__.py              # Modul database
│   │   ├── db_manager.py            # Singleton DatabaseManager, query CRUD, & triggers
│   │   └── models.py                # Dataclass model (Transaction, Category, Target)
│   ├── viewmodels/                  # ViewModel layer (MVVM)
│   │   ├── base_viewmodel.py        # Kelas induk ViewModel
│   │   ├── category_viewmodel.py    # Logika CRUD & filtering kategori
│   │   ├── dashboard_viewmodel.py   # Agregasi data metrik KPI, grafik riil, & kalender
│   │   ├── history_viewmodel.py     # Paginasi virtual, multi-filter, & kalkulasi saldo
│   │   ├── target_viewmodel.py      # Alokasi tabungan, progres target, & validasi
│   │   └── transaction_input_vm.py  # Validasi form input dan penyimpanan transaksi
│   └── views/                       # Lapisan UI antarmuka visual
│       ├── components/              # Komponen widget yang dapat digunakan ulang
│       │   ├── calendar_widget.py   # Kalender transaksi bulanan interaktif
│       │   ├── chart_widget.py      # Kanvas grafik tren kustom (QPainter)
│       │   ├── header.py            # Komponen header halaman
│       │   ├── sidebar.py           # Navigasi sidebar dinamis
│       │   ├── summary_card.py      # Kartu ringkasan metrik KPI
│       │   ├── target_card.py       # Kartu target dengan progress bar visual
│       │   ├── elided_label.py      # Label responsif dengan elipsis
│       │   └── settings_dialog.py   # Pengaturan storage, keamanan, dan backup
│       ├── dialogs/                 # Dialog modal (Kategori, Target, Nabung)
│       ├── pages/                   # Halaman visual utama
│       │   ├── category_view.py     # Grid visual kategori (CRUD Grid)
│       │   ├── dashboard_view.py    # Dashboard analitik utama
│       │   ├── history_view.py      # Tabel riwayat transaksi (CRUD Table)
│       │   ├── target_view.py       # Grid target keuangan & alokasi dana
│       │   └── transaction_input.py # Form input transaksi visual (CRUD Form)
│       └── main_window.py           # Jendela utama aplikasi & routing navigasi
├── src/storage/                     # File system, enkripsi, cache, attachment, backup
│   ├── paths.py                      # Lokasi terpusat di bawah data/
│   ├── file_store.py                 # Atomic write dan operasi file aman
│   ├── config.py                     # Konfigurasi JSON versioned
│   ├── crypto.py                     # Fernet + Windows DPAPI
│   ├── cache.py                      # Cache terenkripsi, TTL, data_version
│   ├── attachments.py                # Penyimpanan lampiran terenkripsi
│   └── backup.py                     # Snapshot SQLite dan restore .kmbak
├── tests/                           # Pengujian unit otomatis (30 unit tests)
│   ├── test_comprehensive.py        # Pengujian integrasi modul
│   ├── test_crud_persistence.py     # Pengujian keandalan operasi CRUD dan SQLite
│   ├── test_storage.py               # Pengujian config, crypto, cache, attachment, backup
│   └── test_ui_smoke.py              # Pengujian layout offscreen tanpa overflow horizontal
├── tools/                           # Utilitas operasional & administrasi
│   ├── demo_crud_persistence.py     # Skrip demo alur CRUD untuk presentasi
│   ├── inspect_database.py          # Inspeksi isi tabel database via terminal
│   ├── reset_database.py            # CLI manajemen & pembersihan database (--clean / --demo)
│   ├── stress_concurrency_test.py   # Uji beban konkurensi multi-thread
│   └── stress_memory_test.py        # Uji beban alokasi memori
├── main.py                          # Entry point aplikasi
└── README.md                        # Dokumentasi singkat repositori
```

---

## 4. Fitur & Komponen Visual Utama

### 1. Dashboard Eksekutif (`DashboardView`)
* **Kartu KPI Utama**: Menampilkan Saldo Saat Ini, Total Pemasukan, Total Pengeluaran, dan Total Target yang teragregasi secara reaktif dari database.
* **Grafik Garis Kustom (`ChartCanvas`)**: Digambar langsung menggunakan `QPainter` dan `paintEvent` tanpa pustaka pihak ketiga yang berat. Menampilkan tren pemasukan, pengeluaran, dan alokasi tabungan dengan selector periode (*Minggu ini, Bulan ini, Tahun ini*).
* **Kalender Transaksi Bulanan (`CalendarWidget`)**: Visualisasi kalender yang menampilkan label chip riil (-Rp80k, +Rp100k) pada tanggal terjadinya transaksi.
* **Aktivitas Terbaru**: Menampilkan 6 transaksi teranyar dan kartu pratinjau target aktif.

### 2. Form Input Visual (`TransactionInputView` - Operasi CRUD Form)
* Validasi formulir secara visual (pilihan jenis: Pemasukan / Pengeluaran).
* Auto-formatting mata uang Rupiah secara langsung saat mengetik (`textChanged`).
* Pemuatan kategori dinamis sesuai jenis transaksi terpilih.
* Penghitung karakter *live* `0/100` pada kolom catatan.
* Notifikasi Toast animasi saat transaksi berhasil disimpan atau dibatalkan.

### 3. Manajemen Kategori (`CategoryView` - Operasi CRUD Grid)
* Komponen grid responsif menampilkan kartu kategori pengeluaran dan pemasukan.
* Operasi tambah, ubah nama/deskripsi, dan hapus kategori dengan modal dialog khusus.
* Audit trail terpasang pada tooltip kartu kategori (menampilkan ID, waktu pembuatan, dan modifikasi).

### 4. Riwayat Transaksi (`HistoryView` - Operasi CRUD Table)
* Komponen tabel kustom interaktif dengan pagination virtual (default 50 baris per halaman) untuk performa instan pada dataset ribuan baris.
* Multi-filter bar: Filter pencarian kata kunci, tipe transaksi, kategori, dan rentang tanggal.
* Perhitungan otomatis kolom *Saldo Setelah* per transaksi secara kronologis.
* Fitur Ekspor Data ke berkas CSV.
* Audit trail tooltip pada setiap sel tabel (menampilkan UUID, timestamp `created_at`, dan `updated_at`).

### 5. Target Keuangan (`TargetView` - Operasi Alokasi Tabungan)
* Pelacakan progres tabungan dengan progress bar persentase dan badge tingkat prioritas (*Tinggi, Sedang, Rendah*).
* Modal **Isi Target / Nabung**: Mengalokasikan dana langsung dari saldo dengan transaksi atomik dan mencatat riwayat alokasi.

---

## 5. Persistensi Data & SQLite Database (Topik Pertemuan 10)

Pada Pertemuan 10, aplikasi dimigrasikan dari status in-memory murni menjadi **Database Relasional Lokal Persisten** menggunakan **SQLite 3**.

### Skema Basis Data Relasional

```sql
-- 1. Kategori Transaksi
CREATE TABLE categories (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Target Keuangan
CREATE TABLE targets (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    target_amount INTEGER NOT NULL,
    collected_amount INTEGER DEFAULT 0,
    start_date TEXT,
    deadline_date TEXT,
    priority TEXT DEFAULT 'Sedang',
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Alokasi Tabungan ke Target
CREATE TABLE target_allocations (
    id TEXT PRIMARY KEY,
    target_id TEXT NOT NULL,
    target_name TEXT NOT NULL,
    amount INTEGER NOT NULL,
    date TEXT NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (target_id) REFERENCES targets(id) ON DELETE CASCADE
);

-- 4. Transaksi Keuangan
CREATE TABLE transactions (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    category TEXT NOT NULL,
    amount INTEGER NOT NULL,
    date TEXT NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Pengaturan Aplikasi
CREATE TABLE app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
```

### Fitur Kunci Lapisan Database:
1. **Mode WAL (Write-Ahead Logging)**: Menjamin konkurensi tinggi di mana proses pembacaan data oleh UI tidak terblokir oleh operasi penulisan transaksi.
2. **Indeks Performa**: Indeks SQL pada kolom `date`, `type`, `category`, dan `created_at` untuk mempercepat kueri filtering dan agregasi.
3. **Trigger Audit Otomatis**: Trigger SQL `AFTER UPDATE` yang secara otomatis memperbarui nilai kolom `updated_at = CURRENT_TIMESTAMP` saat data dimodifikasi.
4. **Foreign Key Cascading**: Integritas referensial terjamin; penghapusan target akan secara otomatis membersihkan alokasi terkait.
5. **Self-Healing & Auto-Creation**: Jika berkas `data/keuangan_mandiri.db` dihapus secara manual, aplikasi akan secara otomatis membuat ulang skema database lengkap dan menyemai 12 template kategori standar.

---

## 6. Riwayat & Linimasa Pengembangan

| Fase / Pertemuan | Fokus Pengembangan | Pencapaian Utama |
|---|---|---|
| **Fase 1: Desain & Layout** | Desain Antarmuka Visual & Palet Warna | Implementasi palet warna *Sage Pastel*, navigasi Sidebar kustom, komponen Header, dan rancangan halaman dasar. |
| **Fase 2: Arsitektur MVVM** | Pemisahan Tanggung Jawab & ViewModels | Penerapan arsitektur MVVM penuh, pemisahan View dan logika bisnis, pembuatan `EventBus` reaktif, dan formulir input transaksi visual. |
| **Fase 3: Komponen Grafis** | Analitik Visual Kustom | Pembuatan `ChartCanvas` berbasis `QPainter` tanpa lag, pembuatan `CalendarWidget` bulanan interaktif, dan integrasi modal dialog. |
| **Fase 4: Optimasi Konkurensi** | Penanganan Dataset Skala Besar | Pembuatan `FilterTransactionsWorker` (`QThread`), virtual pagination 50 baris per halaman, pengujian 2.000 data transaksi dengan responsivitas 0 ms UI freeze. |
| **Fase 5: Pertemuan 10** | CRUD Penuh & Data Persistence | Migrasi ke SQLite 3 lokal, implementasi WAL mode, audit trail tooltip visual, perbaikan reaktivitas dashboard, pembuatan tool inspeksi dan reset DB. |

---

## 7. Panduan Menjalankan & Menguji Proyek

### 1. Menjalankan Aplikasi Utama
Pastikan Python 3.13 dan PySide6 telah terpasang:
```powershell
py -3.13 main.py
```

### 2. Menginspeksi Data Langsung di Database
Untuk melihat data riil yang tersimpan di dalam tabel SQLite melalui terminal:
```powershell
py -3.13 tools/inspect_database.py
```

### 3. Mengelola & Mereset Database
Aplikasi menyediakan skrip CLI mandiri untuk mengelola kondisi database:

* **Mereset database menjadi bersih/kosong** (siap untuk input data mandiri):
  ```powershell
  py -3.13 tools/reset_database.py --clean
  ```
* **Memulihkan dataset demo 2.000 transaksi** (untuk demonstrasi performa dan presentasi):
  ```powershell
  py -3.13 tools/reset_database.py --demo
  ```
* **Mode interaktif dengan menu pilihan**:
  ```powershell
  py -3.13 tools/reset_database.py
  ```

### 4. Menjalankan Seluruh Unit Test
Aplikasi dilengkapi pengujian unit otomatis yang mencakup fungsionalitas CRUD, integritas thread, dan persistensi database:
```powershell
py -3.13 -m unittest discover -s tests
```
*(Seluruh 30 unit test terverifikasi sukses, termasuk storage, encryption, backup, attachment, dan offscreen UI smoke test).*

---

## 8. Kesimpulan

Proyek **Keuangan Mandiri** telah berevolusi dari sekadar prototipe antarmuka grafis menjadi aplikasi desktop manajemen keuangan yang tangguh, modular, dan siap pakai. Dengan pemenuhan capaian **Pertemuan 10 (CRUD & Data Persistence)**, aplikasi ini menggabungkan keindahan estetika pemrograman visual PySide6 dengan keandalan database industri SQLite 3 dan pemrosesan asinkron multi-threading.
