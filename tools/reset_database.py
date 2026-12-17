"""
Tool CLI: Reset & Pengelolaan Data SQLite
Aplikasi Keuangan Mandiri (PySide6 / SQLite)

Digunakan untuk mereset seluruh data aplikasi agar bersih/kosong
sehingga pengguna dapat mengisi data transaksi dan target sendiri dari awal.
"""
import os
import sys
import argparse

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.database.db_manager import DatabaseManager


def print_banner():
    print("=" * 70)
    print("       PENGELOLAAN & RESET DATABASE LOKAL (SQLITE) - KEUANGAN")
    print("=" * 70)


def reset_clean(keep_categories: bool = True):
    """Mereset data transaksi dan target, opsi mempertahankan kategori."""
    db = DatabaseManager.instance()
    db.reset_database(keep_categories=keep_categories)
    
    print("\n[V] PROSES RESET DATABASE BERHASIL!")
    print(f"    - Berkas Database : {db.db_path}")
    print(f"    - Transaksi       : 0 baris (KOSONG)")
    print(f"    - Target Tabungan : 0 baris (KOSONG)")
    print(f"    - Alokasi Target  : 0 baris (KOSONG)")
    
    cats = db.get_all_categories()
    if keep_categories:
        print(f"    - Kategori        : {len(cats)} kategori dipertahankan (Makan, Gaji, dll.)")
        print("      (Anda bisa langsung membuka aplikasi dan menginput transaksi baru!)")
    else:
        print("    - Kategori        : 0 baris (KOSONG TOTAL)")
        print("      (Anda perlu menambahkan kategori terlebih dahulu di menu Kategori)")
    print("=" * 70)


def restore_demo():
    """Mengisi ulang 2.000 transaksi simulasi untuk keperluan demo/pengujian."""
    db = DatabaseManager.instance()
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM app_settings WHERE key = 'database_initialized';")
    cursor.execute("DELETE FROM transactions;")
    cursor.execute("DELETE FROM target_allocations;")
    cursor.execute("DELETE FROM targets;")
    cursor.execute("DELETE FROM categories;")
    conn.commit()
    cursor.close()
    
    # Re-trigger demo seeding
    db._seed_initial_data_if_empty()
    db.seed_demo_dataset()
    
    txs = db.get_all_transactions()
    cats = db.get_all_categories()
    targets = db.get_all_targets()
    print("\n[V] DATA DEMO BERHASIL DIPULIHKAN!")
    print(f"    - Total Transaksi : {len(txs):,} baris")
    print(f"    - Total Kategori  : {len(cats)} kategori")
    print(f"    - Total Target    : {len(targets)} target")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="Tool Reset Database SQLite Keuangan")
    parser.add_argument("--clean", action="store_true", help="Reset transaksi & target, simpan template kategori")
    parser.add_argument("--all", action="store_true", help="Reset total 100 persen (termasuk kategori)")
    parser.add_argument("--demo", action="store_true", help="Pulihkan 2000 data transaksi demo")
    args = parser.parse_args()

    print_banner()

    if args.clean:
        reset_clean(keep_categories=True)
        return
    elif args.all:
        reset_clean(keep_categories=False)
        return
    elif args.demo:
        restore_demo()
        return

    # Interactive Prompt
    print("\nPilih opsi reset data di bawah ini:")
    print("  [1] Reset Bersih (Rekomendasi):")
    print("      Kosongkan riwayat transaksi & target ke 0.")
    print("      Template kategori (Makan, Transport, Gaji, dll.) tetap dipertahankan")
    print("      agar Anda bisa langsung mengisi transaksi dari form input.")
    print()
    print("  [2] Reset Bersih Total (100% Kosong):")
    print("      Kosongkan seluruh transaksi, target, dan kategori.")
    print("      Aplikasi akan benar-benar kosong dari nol.")
    print()
    print("  [3] Pulihkan Data Demo (2.000 Transaksi):")
    print("      Isi kembali data transaksi contoh untuk keperluan presentasi/pengujian.")
    print()
    print("  [0] Batalkan")
    print("-" * 70)

    try:
        choice = input("Masukkan pilihan Anda [1/2/3/0]: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nDibatalkan.")
        return

    if choice == "1":
        reset_clean(keep_categories=True)
    elif choice == "2":
        reset_clean(keep_categories=False)
    elif choice == "3":
        restore_demo()
    else:
        print("\nOperasi dibatalkan. Tidak ada data yang diubah.")


if __name__ == "__main__":
    main()
