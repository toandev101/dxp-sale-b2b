# Opero Ordering — Bản đồ Thị trường F&B Việt Nam & Pipeline B2B

Hệ thống thu thập đa nguồn (OpenStreetMap Overpass, Google Places API, GrabFood JSON), chuẩn hóa & gom chuỗi nhà hàng (**lọc mặc định > 3 chi nhánh**), chấm điểm **Lead Score / Tier A–B–C**, và quản lý tiếp cận Sales B2B cho giải pháp **Opero Ordering (opero.vn)**.

## Kiến trúc dự án

```text
dxp-sale-b2b/
├── docker-compose.yml                  # PostgreSQL 16
├── db/
│   ├── schema.sql                      # Schema bảng brands (B2B CRM), branches, import_runs
│   └── migrations/002_b2b_sales.sql    # Migration bổ sung cột B2B Sales
├── pipeline/                           # Python CLI thu thập & xử lý dữ liệu
│   ├── src/
│   │   ├── geogrid.py                  # Lưới tọa độ 10 tỉnh/TP trọng điểm VN + adaptive quadtree
│   │   ├── osm_connector.py            # Connector OpenStreetMap Overpass API (miễn phí 100%)
│   │   ├── google_places_connector.py  # Connector Google Places API (New) theo lưới tọa độ
│   │   ├── normalizer.py               # Chuẩn hóa tên thương hiệu & khử trùng lặp
│   │   ├── enrichment.py               # Phân tầng Tier A/B/C, Ordering Status & Lead Score (0-100)
│   │   ├── importer.py                 # Upsert PostgreSQL & tính lại toàn bộ chỉ số
│   │   └── cli.py                      # CLI điều khiển
│   └── data/sample_grabfood_vn.json    # Dữ liệu mẫu chuẩn API GrabFood
└── web/                                # Next.js Dashboard + B2B Sales CRM
```

## 1. Khởi chạy PostgreSQL & cài đặt Python Pipeline

```bash
docker compose up -d

python3 -m venv pipeline/.venv
source pipeline/.venv/bin/activate
pip install -r pipeline/requirements.txt

# Khởi tạo schema & chạy migrations
python -m pipeline.src.cli init-db
```

## 2. Thu thập dữ liệu F&B Việt Nam

### A. Kéo dữ liệu thật miễn phí từ OpenStreetMap (Overpass API)
```bash
# Xem danh sách 10 tỉnh/TP hỗ trợ & kích thước lưới tọa độ
python -m pipeline.src.cli list-cities

# Kéo dữ liệu thật cho Đà Nẵng, TP.HCM, Hà Nội (hoặc --city all)
python -m pipeline.src.cli fetch-osm --city danang
python -m pipeline.src.cli fetch-osm --city hcm,hanoi
```

### B. Kéo dữ liệu chi tiết từ Google Places API (New)
Thêm `GOOGLE_PLACES_API_KEY=...` vào `.env`, sau đó chạy:
```bash
python -m pipeline.src.cli fetch-google --city danang --max-cells 40 --max-depth 2
```

### C. Import JSON GrabFood & tính lại điểm Lead B2B
```bash
python -m pipeline.src.cli import pipeline/data/sample_grabfood_vn.json
python -m pipeline.src.cli enrich-b2b
python -m pipeline.src.cli stats --min-branches 4
python -m pipeline.src.cli export-csv output/opero-leads.csv --min-branches 4
```

## 3. Chạy Next.js Dashboard

```bash
cd web
npm install
npm run dev
```

Truy cập [http://localhost:3000](http://localhost:3000):
- **Biểu đồ thị trường:** Phân bổ theo Tỉnh/TP, Phân khúc Opero ICP (`Tier A: 4–15 CN`, `Tier B: 16–50 CN`, `Tier C: >50 CN`), Top ngành hàng F&B.
- **Bảng B2B Leads:** Cột **Số chi nhánh**, **Phân khúc**, **Lead Score**, **Ordering / Web**, **SĐT**, và đổi nhanh **Trạng thái Sales** trực tiếp trên bảng.
- **Drawer chi tiết:** Cập nhật trạng thái Sales, SĐT, Website, Ghi chú tiếp cận (lưu thẳng PostgreSQL) và xem toàn bộ danh sách chi nhánh con.
