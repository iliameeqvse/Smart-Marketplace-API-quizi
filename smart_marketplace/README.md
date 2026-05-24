# 🛒 Smart Marketplace API

Django REST Framework-ზე დაფუძნებული ონლაინ მარკეტპლეისის სრული Backend API.

---



### 1. პროექტის clone

```bash
git clone https://github.com/your-username/smart-marketplace.git
cd smart-marketplace
```

### 2. Environment ფაილის მომზადება

```bash
cp .env.example .env
# .env ფაილი შეავსეთ თქვენი მნიშვნელობებით
```

### 3. Docker Compose-ით გაშვება

```bash
docker-compose up --build
```

API ხელმისაწვდომი იქნება: **http://localhost:8000**

Swagger UI: **http://localhost:8000/api/docs/**

---

## ⚙️ Environment Variables

| ცვლადი | მნიშვნელობა | default |
|--------|-------------|---------|
| `SECRET_KEY` | Django secret key | `django-insecure-...` |
| `DEBUG` | Debug mode | `True` |
| `ALLOWED_HOSTS` | Allowed hosts | `*` |
| `DB_NAME` | PostgreSQL DB სახელი | `marketplace_db` |
| `DB_USER` | PostgreSQL მომხმარებელი | `postgres` |
| `DB_PASSWORD` | PostgreSQL პაროლი | `postgres` |
| `DB_HOST` | DB ჰოსტი | `db` |
| `DB_PORT` | DB პორტი | `5432` |
| `REDIS_URL` | Redis URL | `redis://redis:6379/0` |
| `EMAIL_BACKEND` | Email backend | `console` (dev) |
| `EMAIL_HOST_USER` | Gmail მომხმარებელი | `` |
| `EMAIL_HOST_PASSWORD` | Gmail App Password | `` |

---

## 📡 API Endpoints

### Authentication

| Method | URL | აღწერა |
|--------|-----|--------|
| POST | `/api/register/` | რეგისტრაცია (role: seller / customer) |
| POST | `/api/login/` | ლოგინი → JWT tokens |
| POST | `/api/logout/` | ლოგაუთი (refresh token blacklist) |
| POST | `/api/token/refresh/` | Access token-ის განახლება |
| GET/PATCH | `/api/me/` | პროფილის ნახვა / რედაქტირება |

### Products

| Method | URL | აღწერა |
|--------|-----|--------|
| GET | `/api/products/` | პროდუქტების სია (cached, filterable) |
| POST | `/api/products/` | პროდუქტის შექმნა (Seller only) |
| GET | `/api/products/{id}/` | პროდუქტის დეტალი |
| PUT/PATCH | `/api/products/{id}/` | პროდუქტის განახლება (owner Seller) |
| DELETE | `/api/products/{id}/` | პროდუქტის წაშლა (owner Seller) |
| GET | `/api/top-products/` | Top rated პროდუქტები (cached) |

**Filtering პარამეტრები:**
- `min_price`, `max_price` – ფასის დიაპაზონი
- `category` – კატეგორიის ID
- `status` – `available` / `out_of_stock`
- `search` – სახელი / აღწერა
- `ordering` – `price`, `-price`, `created_at`, `-created_at`

### Reviews

| Method | URL | აღწერა |
|--------|-----|--------|
| GET | `/api/products/{id}/review/` | პროდუქტის შეფასებები |
| POST | `/api/products/{id}/review/` | შეფასების დამატება (auth) |
| PATCH | `/api/products/{id}/review/{pk}/` | შეფასების რედაქტირება (ავტორი) |
| DELETE | `/api/products/{id}/review/{pk}/` | შეფასების წაშლა (ავტორი) |

### Orders

| Method | URL | აღწერა |
|--------|-----|--------|
| POST | `/api/orders/` | შეკვეთის განთავსება (Customer only) |
| GET | `/api/orders/` | ჩემი შეკვეთები |
| GET | `/api/orders/{id}/` | შეკვეთის დეტალი |

**Order request body:**
```json
{
  "items": [
    {"product_id": 1, "quantity": 2},
    {"product_id": 3, "quantity": 1}
  ]
}
```

### Other

| Method | URL | აღწერა |
|--------|-----|--------|
| GET/POST | `/api/categories/` | კატეგორიები |
| GET | `/api/stats/` | დღიური სტატისტიკა (staff only) |

---

## ⚡ Celery Tasks

| Task | ტრიგერი | აღწერა |
|------|---------|--------|
| `send_order_confirmation_email` | შეკვეთის შექმნა | Email კლიენტს |
| `update_product_stock_status` | შეკვეთის შექმნა | stock=0 → Out of Stock |
| `compute_daily_statistics` | Cron (00:00) | დღიური შეკვეთები + შემოსავალი |

---

## 🏗 არქიტექტურა

```
smart-marketplace/
├── config/
│   ├── settings.py        ← Django settings
│   ├── urls.py            ← Root URLs
│   ├── celery.py          ← Celery app
│   └── wsgi.py
├── marketplace/
│   ├── models.py          ← User, Product, Order, Review, DailyStatistics
│   ├── serializers.py     ← DRF serializers
│   ├── views.py           ← ViewSets + APIViews
│   ├── urls.py            ← App URLs
│   ├── permissions.py     ← Custom permissions
│   ├── filters.py         ← django-filter FilterSets
│   ├── tasks.py           ← Celery async tasks
│   └── admin.py           ← Django admin
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh
├── requirements.txt
└── .env.example
```

---

##  Role სისტემა

- **Seller** – პროდუქტის შექმნა, განახლება, წაშლა
- **Customer** – პროდუქტის ყიდვა (Order)
- **ორივე** – Review-ების დატოვება, პროდუქტების ნახვა

---

##  ტექნოლოგიები

- **Django 4.2** + **Django REST Framework 3.14**
- **JWT** (Simple JWT) – ავტორიზაცია
- **Redis** – Cache + Celery broker
- **Celery** + **Celery Beat** – Async tasks + Periodic tasks
- **PostgreSQL** – მონაცემთა ბაზა
- **Docker + Docker Compose** – კონტეინერიზაცია
- **drf-spectacular** – Swagger / OpenAPI დოკუმენტაცია
