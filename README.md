💸 Spendly — Smart Expense Tracker & Financial Assistant

Take control of your finances with a sleek, intuitive, and intelligent personal finance manager built with Flask & SQLite. ✨

✨ Features

🔐 Secure Authentication: User registration and login powered by secure password hashing (werkzeug.security).

🚀 Instant Demo Mode: Test drive the app immediately with preloaded realistic mock data and transaction history using the /demo endpoint.

📊 Smart Insights & Financial Health: Automatic monthly pacing projections, expense spike warnings, and an overall financial health score based on your savings rate.

🎯 Budgeting & Savings Goals: Set monthly spending limits with progress alerts and track personal milestones (like emergency funds or big purchases).

🏷️ Categorized Transactions: Seamlessly log income and expenses across categories like Food 🍔, Shopping 🛍️, Transport 🚗, Bills 💡, and more.

📥 CSV Data Export: Export your monthly transaction history directly to CSV for external record-keeping.

🌙 Light & Dark Themes: Customizable visual appearance to suit your style preference.

🛠️ Tech Stack

Backend: Python, Flask, SQLite (sqlite3)

Security: Werkzeug Security (Password Hashing), Secure HTTP-Only Sessions

Frontend: HTML5, CSS3, JavaScript (Rendered via Jinja2 templates)

Data Handling: CSV export utilities, built-in statistical insights (statistics module)

🚀 Getting Started

Follow these simple steps to run the project locally on your machine:

1. Clone the Repository

git clone https://github.com/your-username/expense-tracker.git
cd expense-tracker


2. Set Up a Virtual Environment (Recommended)

python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate


3. Install Dependencies

pip install -r requirements.txt


4. Run the Application

python app.py


Open your browser and navigate to http://127.0.0.1:5000 🌟

(Pro tip: Visit http://127.0.0.1:5000/demo to log in instantly with a pre-populated demo account!)

📂 Project Structure

📦 expense-tracker
├── 📄 app.py              # Main Flask application, database schema, and API routes
├── 📄 requirements.txt    # Project dependencies
├── 📁 templates/          # HTML templates (app.html, login.html)
└── 🗄️ expense.db          # SQLite database (auto-created on first run)


💡 Smart Insights Engine

Spendly doesn't just log numbers—it analyzes your habits!

Pacing Alerts: Calculates whether your current daily spend will exceed your monthly budget.

Anomaly Detection: Spots unusual spending spikes above your statistical average.

Actionable Tips: Suggests small percentage reductions in top expense categories to maximize your savings rate.

🤝 Contributing

Contributions, bug reports, and feature requests are always welcome! Feel free to open an issue or submit a pull request.

Fork the Project (https://github.com/your-username/expense-tracker/fork)

Create your Feature Branch (git checkout -b feature/AmazingFeature)

Commit your Changes (git commit -m 'Add some AmazingFeature')

Push to the Branch (git origin push feature/AmazingFeature)

Open a Pull Request
