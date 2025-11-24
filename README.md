# ✅ Description

FRIDA is a modern web application for intelligent data extraction.

---

## 🎨 UI Mockup

The UI/UX design for FRIDA was created in Figma and can be viewed here:

👉 [FRIDA Mockup in Figma](https://www.figma.com/design/rHT6uEjbeJah6M9SEClapF/Mockup-FRIDA?node-id=0-1&t=K3C7OpfsQyhWMERZ-1)

---

# 🚀 Getting Started

Follow these steps to set up the development environment:

## 🔁 1. Clone the actual Repository

```bash
git clone https://gitlab.cc-asp.fraunhofer.de/fraunhofer-iao-applied-ai/studienprojekte/ss2025-datenextraktion.git

```

## 🐳 2. Run Databases, Backend and FrontEnd with Docker for Development or Production

In the root directory of the project, run the following command to **build and start all services** (PostgreSQL, MinIO, Backend, Frontend):

For local development , before running , change the .env File of frontend and backend to be .env.development. If running on the VM , keep those files to .env.production. Then run :

```bash
docker compose  up -d --build --remove-orphans
```

### 🔧 Env Configuration

If you want to run the backend in production (in VDI for testing purposes) , then run docker-compose --env-file backend/.env.production up -d --build

# 🛠 Tech Stack

## Frontend :

- **React (TypeScript)** — component-based frontend framework
- **Vite** — blazing-fast dev/build tool
- **Tailwind CSS v4** — modern utility-first styling
- **ShadCN UI** — accessible, elegant component system
- **Zustand** — minimal global state management
- **React Query** — fetching, caching, and updating data
- **JWT** — secure token-based authentication

## Backend :

- **Python**
- **Fast API**
- **JWT** — secure token-based authentication

---

# 🤝 Contributing

Contributions are welcome!  
To propose changes:

1. Fork the repository
2. Create a feature branch
3. Push your changes
4. Submit a merge request

Please follow our code style and structure guidelines.

---

# 📄 License

This project is licensed for academic use by Fraunhofer IAO as part of the Studienprojekt SS2025.

---

# 👨‍💻 Authors

Developed by the FRIDA student team  
Supervised by the Applied AI Group, Fraunhofer IAO
