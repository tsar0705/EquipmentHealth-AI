# EquipmentHealth AI – User Guide

## 1. Starting the Application

EquipmentHealth AI runs as two local processes on your Windows machine:
1. **Local FastAPI Backend (`127.0.0.1:8000`)**: Run `.\scripts\start_backend.ps1`.
2. **WPF Desktop Client**: Run `.\scripts\start_desktop.ps1` (or launch `EquipmentHealthAI.Wpf.exe` from `desktop\src\EquipmentHealthAI.Wpf\bin\Release\net10.0-windows\`).

> If the backend is offline when you open the desktop app, the header displays **Backend Disconnected**. Start the backend and click **Retry / Refresh**.

---

## 2. Application Views

### A. Dashboard
- Displays KPI summary cards (**Total Observations**, **Predicted Failures**, **High / Critical Risk**, **Avg Failure Probability**).
- Filter by **Product Variant** (`All`, `L`, `M`, `H`), **Risk Tier** (`All`, `Low`, `Moderate`, `High`, `Critical`), and **Batch ID**.
- **Charts (`OxyPlot.Wpf`)**:
  - *Demonstration Risk Tier Distribution*: Aggregated across the full filtered dataset.
  - *Torque vs Rotational Speed* & *Tool Wear Distribution*: Plotted from the first 500 matching observations to keep rendering responsive.

### B. CSV Import
- Click **Browse CSV File...** to select an AI4I-compatible CSV (`Product ID`, `Type`, `Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`, optional `UDI` and `Machine failure`).
- Click **Upload & Run Risk Assessment**.
- Accepted vs. rejected row counts and row-level validation reasons appear below. Valid rows are committed atomically; repeated imports create a new batch without overwriting prior data.
- **Cancel Request** aborts the client HTTP wait, but does not roll back a batch already committed by the server.

### C. Observation Explorer
- Browse observations 50 rows at a time using **Previous** / **Next** pagination.
- Filter by **Variant**, **Risk Tier**, or **Batch ID**, sort the current page, select a row, and click **Inspect Selected**.

### D. Observation Inspection
- Shows database/dataset identifiers, product quality variant, all 5 sensor readings, derived engineering features (`ΔT`, `Mechanical Power [W]`, `Overstrain Index [min·Nm]`), calibrated probability, binary threshold (`0.2993`), demonstration risk tier, and **Advisory Only** recommendations with observed evidence.

### E. Reports & History
- Select **Variant**, **Risk Tier**, and **Batch ID** filters, then click **Export CSV...** or **Export PDF...** to save a report via the native Windows Save dialog.
- All exports are logged in **Local Report Export History** in SQLite.
