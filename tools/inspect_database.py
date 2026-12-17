"""
Utility Skrip: SQLite Database Inspector
Menampilkan data riil yang tersimpan di dalam database lokal (data/keuangan_mandiri.db)
secara rapi dan terstruktur di terminal/console.
"""
import os
import sqlite3
import sys

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "keuangan_mandiri.db")


def inspect():
    if not os.path.exists(DB_PATH):
        print(f"[!] Berkas database belum ditemukan di: {DB_PATH}")
        print("    Jalankan aplikasi terlebih dahulu untuk membuat database otomatis.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print("=" * 80)
    print("           INSPEKSI DATABASE SQLITE: KEUANGAN MANDIRI")
    print(f"           Lokasi: {DB_PATH}")
    print("=" * 80)

    # 1. Ringkasan Tabel & Ukuran
    cursor.execute("SELECT COUNT(*) AS c FROM transactions;")
    tx_count = cursor.fetchone()["c"]

    cursor.execute("SELECT COUNT(*) AS c FROM categories;")
    cat_count = cursor.fetchone()["c"]

    cursor.execute("SELECT COUNT(*) AS c FROM targets;")
    tgt_count = cursor.fetchone()["c"]

    cursor.execute("SELECT COUNT(*) AS c FROM target_allocations;")
    alloc_count = cursor.fetchone()["c"]

    size_kb = os.path.getsize(DB_PATH) / 1024.0

    print(f"\n[STATISTIK DATABASE]")
    print(f"  * Ukuran Berkas   : {size_kb:.2f} KB")
    print(f"  * Total Transaksi : {tx_count:,} baris")
    print(f"  * Total Kategori  : {cat_count} baris")
    print(f"  * Total Target    : {tgt_count} baris")
    print(f"  * Total Alokasi   : {alloc_count} baris")

    # 2. Transaksi Terbaru (Maksimal 10 data terbaru)
    print(f"\n[10 DATA TRANSAKSI TERBARU (TABEL: transactions)]")
    cursor.execute("""
        SELECT id, type, category, amount, date, notes, created_at, updated_at
        FROM transactions
        ORDER BY created_at DESC, rowid DESC
        LIMIT 10;
    """)
    txs = cursor.fetchall()
    if not txs:
        print("  (Belum ada transaksi. Silakan input transaksi lewat aplikasi!)")
    else:
        header = f"  {'ID':<12} | {'TIPE':<11} | {'KATEGORI':<15} | {'JUMLAH (RP)':>12} | {'TANGGAL':<10} | {'CATATAN':<20} | {'CREATED AT'}"
        print(header)
        print("  " + "-" * (len(header) - 2))
        for t in txs:
            notes = (t["notes"][:18] + "..") if len(t["notes"] or "") > 20 else (t["notes"] or "-")
            print(f"  {t['id']:<12} | {t['type']:<11} | {t['category']:<15} | {t['amount']:>12,} | {t['date']:<10} | {notes:<20} | {t['created_at']}")

    # 3. Target Keuangan
    print(f"\n[TARGET KEUANGAN (TABEL: targets)]")
    cursor.execute("SELECT id, name, target_amount, collected_amount, deadline_date, priority, created_at FROM targets;")
    targets = cursor.fetchall()
    if not targets:
        print("  (Belum ada target keuangan.)")
    else:
        header = f"  {'ID':<8} | {'NAMA TARGET':<18} | {'TARGET (RP)':>13} | {'TERKUMPUL (RP)':>14} | {'DEADLINE':<12} | {'PRIORITAS'}"
        print(header)
        print("  " + "-" * (len(header) - 2))
        for tgt in targets:
            print(f"  {tgt['id']:<8} | {tgt['name']:<18} | {tgt['target_amount']:>13,} | {tgt['collected_amount']:>14,} | {tgt['deadline_date']:<12} | {tgt['priority']}")

    # 4. Pengaturan Sistem
    print(f"\n[PENGATURAN SISTEM (TABEL: app_settings)]")
    cursor.execute("SELECT key, value FROM app_settings;")
    settings = cursor.fetchall()
    for s in settings:
        print(f"  * {s['key']:<22} : {s['value']}")

    print("\n" + "=" * 80)
    cursor.close()
    conn.close()


if __name__ == "__main__":
    inspect()
