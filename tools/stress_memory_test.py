"""
Memory Stress & Leak Detection Benchmark Tool.
Simulates massive dataset injection, measures heap allocation (tracemalloc),
tracks QObject proliferation, and profiles memory bottlenecks.
"""
import sys
import os
import time
import tracemalloc

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication
from src.core.mock_data import mock_store, TransactionModel, TransactionType
from src.viewmodels.history_viewmodel import HistoryViewModel
from src.views.pages.history_view import HistoryView
from src.core.assets import AppIcons, get_svg_icon, get_svg_pixmap

def run_stress_benchmark(batch_sizes=[100, 500, 1000, 3000, 5000]):
    print("=" * 70)
    print("      MEMORY & RESOURCE STRESS TEST - KEUANGAN MANDIRI APP")
    print("=" * 70)
    
    app = QApplication.instance() or QApplication(sys.argv)
    
    tracemalloc.start()
    
    vm = HistoryViewModel()
    view = HistoryView(vm)
    view.resize(1150, 720)
    view.show()
    
    print(f"\n[PHASE 1] Base UI Initialization:")
    current_mem, peak_mem = tracemalloc.get_traced_memory()
    print(f"  - Initial Heap RAM: {current_mem / 1024:.2f} KB | Peak: {peak_mem / 1024:.2f} KB")
    print(f"  - Initial Table Rows: {view.table.rowCount()}")

    print("\n[PHASE 2] Stress Testing with Large Datasets:")
    print(f"{'Batch Size':<12} | {'Time (s)':<10} | {'Current RAM (MB)':<18} | {'Peak RAM (MB)':<15} | {'Table Rows':<10}")
    print("-" * 72)
    
    for count in batch_sizes:
        start_time = time.perf_counter()
        
        # 1. Generate massive transactions
        new_txs = []
        for i in range(count):
            t_type = TransactionType.PEMASUKAN if i % 2 == 0 else TransactionType.PENGELUARAN
            new_txs.append(TransactionModel(
                id=f"stress_{count}_{i}",
                type=t_type,
                category="Gaji" if t_type == TransactionType.PEMASUKAN else "Makan",
                amount=50000 + (i * 1000),
                date="27/09/2026",
                notes=f"Automated benchmark stress testing item {i+1}"
            ))
            
        mock_store.transactions = new_txs
        
        # 2. Trigger ViewModel refresh and View rendering
        vm.refresh()
        app.processEvents()
        
        elapsed = time.perf_counter() - start_time
        current_mem, peak_mem = tracemalloc.get_traced_memory()
        
        print(f"{count:<12} | {elapsed:<10.3f} | {current_mem / (1024*1024):<18.2f} | {peak_mem / (1024*1024):<15.2f} | {view.table.rowCount():<10}")
        
    print("\n[PHASE 3] Memory Allocation Hotspots (Top 5 Allocators):")
    snapshot = tracemalloc.take_snapshot()
    top_stats = snapshot.statistics('lineno')
    for stat in top_stats[:5]:
        print(f"  {stat}")
        
    print("\n" + "=" * 70)
    print("Stress benchmark complete.")
    print("=" * 70)

if __name__ == '__main__':
    run_stress_benchmark()
