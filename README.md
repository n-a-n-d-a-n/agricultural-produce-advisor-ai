# 🌿 KrishiAdvisor AI — Smart Farmer Decision Support System

[![Python](https://img.shields.io/badge/Python-3.9+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.1.3-000000?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![Scikit-Learn](https://img.shields.io/badge/Scikit--Learn-1.8.0-F7931E?style=for-the-badge&logo=scikit-learn&logoColor=white)](https://scikit-learn.org)
[![Bootstrap 5](https://img.shields.io/badge/Bootstrap-5.3-7952B3?style=for-the-badge&logo=bootstrap&logoColor=white)](https://getbootstrap.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)

**KrishiAdvisor AI** is an intelligent, bilingual (Marathi & English) decision-support platform designed for farmers in Maharashtra, India. It combines **Machine Learning price forecasting**, **priority-queue stock expiry monitoring**, **JWT REST APIs**, and a **glassmorphism UI** to help farmers decide *when to sell, store, or process* their harvested crops for maximum profit.

---

## 🌟 Key Features

### 🤖 1. AI Crop Price Forecasting
- Trained ML regression models (RandomForest / Gradient Boosting) covering **30+ essential agricultural crops** (Onion, Soybean, Tomato, Wheat, Mango, Grapes, Pomegranate, etc.).
- Provides **4-month ahead monthly mandi price predictions** with confidence ranges and expected profit margins.
- Recommends tailored strategies (e.g. *Sell Immediately*, *Store in Cold Storage*, or *Process into Value-Added Products*).

### 🔔 2. Smart Stock Expiry Monitoring
- Tracks stored crop inventory and calculates remaining shelf-life based on storage conditions (*Home Storage*, *Cold Storage*, *Warehouse*).
- Utilizes a **Min-Heap Priority Queue algorithm** to sort crop batches by urgency:
  - 🔴 **CRITICAL (0–15 days remaining)**: *Sell Immediately*
  - 🟠 **WARNING (16–30 days remaining)**: *Sell Within 15 Days*
  - 🔵 **MODERATE (31–45 days remaining)**: *Plan Sale Strategy*
  - 🟢 **SAFE (46–60 days remaining)**: *Safe to Hold*

### 🔐 3. Enterprise-Grade Security & Dual-Layer Auth
- **Salted Password Hashing**: Built on `werkzeug.security` (`pbkdf2`/`scrypt`) with seamless backward compatibility and automatic hash migration for legacy accounts.
- **JWT Bearer Token API Auth**: Secure REST endpoints supporting `Authorization: Bearer <token>` for mobile app and web integration.
- **Session Security**: Enforces `HttpOnly` and `SameSite=Lax` cookies to prevent XSS and CSRF vulnerability.
- **HTTP Security Headers**: Auto-injected headers (`X-Content-Type-Options`, `X-Frame-Options`, `X-XSS-Protection`).

### 📍 4. Complete Maharashtra Regional Autocomplete
- Comprehensive coverage of **all 36 Districts of Maharashtra**.
- **Smart Village-to-District Lookup**: Typing any town/village (e.g. `Telhara`, `Baramati`, `Sangamner`, `Warud`, `Pandharpur`) automatically selects the correct district (`Akola`, `Pune`, `Ahmednagar`, `Amravati`, `Solapur`).

### 🎨 5. Glassmorphism UI & Bilingual Support
- Built with a modern **Glassmorphism CSS design system** (`backdrop-filter: blur(14px)`), smooth micro-animations, and responsive cards.
- Instant 1-click **Marathi ⇄ English** toggle for accessibility across rural regions.

---

## 🏗️ Project Architecture & Tech Stack

- **Backend**: Python 3.9+, Flask 3.1.3, SQLite3, PyJWT 2.10
- **Machine Learning**: Scikit-Learn 1.8.0, Pandas 3.0, NumPy 2.4
- **Frontend**: Vanilla CSS (Custom Tokens & Glassmorphism), JavaScript (ES6+), Bootstrap 5.3, Chart.js 4.4
- **Production Server**: Gunicorn WSGI

```
krishi_v2/
├── app.py                      # Flask Application Server & REST Endpoints
├── database.py                 # SQLite Database Management & Schema
├── ai_engine.py                # Machine Learning Inference Engine
├── jwt_helper.py               # HS256 JWT Token Generation & Verification
├── train_models.py             # Crop Model Training Script
├── requirements.txt            # Python Package Dependencies
├── Procfile                    # Cloud Deployment Process File
├── .gitignore                  # Git Exclusion Rules
├── dsa/                        # Stock Expiry Data Structures & Algorithms
├── models/                     # Trained ML Model Files & Scalers (.pkl, .json)
├── templates/                  # Jinja2 HTML Templates (Glassmorphism UI)
└── uploads/                    # User File Uploads
```

---

## ⚡ Quick Start (Run Locally)

### 1. Clone the Repository
```bash
git clone https://github.com/n-a-n-d-a-n/agricultural-produce-advisor-ai.git
cd agricultural-produce-advisor-ai
```

### 2. Create & Activate Virtual Environment
```bash
# Windows
python -m venv venv
.\venv\Scripts\activate

# Linux / macOS
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Initialize Database & Run Server
```bash
python app.py
```

Open your browser and navigate to **`http://127.0.0.1:5000`**.

---

## 📡 REST API Reference

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :---: |
| `POST` | `/api/login` | Authenticates user & issues JWT Bearer token | No |
| `POST` | `/api/register` | Registers a new farmer account | No |
| `GET` | `/api/verify-token` | Validates JWT token claims | Yes (Bearer) |
| `GET` | `/api/user` | Returns authenticated user profile | Yes (Bearer) |
| `POST` | `/api/predict` | Runs ML price prediction for given crop | Yes (Bearer/Session) |
| `GET` | `/api/crops` | Returns JSON list of available crops | No |
| `POST` | `/api/auth/change-password` | Updates user password | Yes (Bearer/Session) |

---

## ☁️ Cloud Deployment Guide

This project is pre-configured for 1-click deployment on platforms like **Render**, **Railway**, or **Heroku**:

1. Push code to your GitHub repository.
2. Create a new **Web Service** on [Render.com](https://render.com).
3. Select your repository — Render automatically detects `requirements.txt` and `Procfile`.
4. Set **Start Command**: `gunicorn app:app`.
5. Click **Deploy**.

---

## 🤝 Contributing

Contributions are welcome! Feel free to open an **Issue** or submit a **Pull Request**.

---

## 📜 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
