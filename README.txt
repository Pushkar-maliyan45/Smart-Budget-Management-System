SMART BUDGET MANAGEMENT SYSTEM

FEATURES
1. User registration, login, profile update and password change
2. Dashboard with income, expenses, balance and current-month budget
3. Add, edit, delete and categorize income/expenses
4. Monthly and category-wise budget planning
5. Savings goals with progress and contributions
6. Financial charts and automatic spending insights
7. Recurring income/expense rules (posted when due when dashboard is opened)
8. Budget notifications and category budget alerts
9. Transaction history with search and date/category filters
10. CSV transaction export

RUN IN VS CODE (Windows)
1. Open this project folder in VS Code.
2. Open Terminal in this folder.
3. Create a virtual environment if needed:
   python -m venv venv
4. Activate it:
   venv\Scripts\activate
5. Install packages:
   pip install -r requirements.txt
6. Run:
   python app.py
7. Open http://127.0.0.1:5000 in your browser.

DATABASE NOTE
The supplied budget.db is retained. New feature tables are created automatically
when app.py starts; existing users and transaction records are not deleted.
For safety, keep a copy of budget.db before making further database changes.

SECURITY NOTE
Change SMART_BUDGET_SECRET to a long random value before deployment. The app
migrates an existing plain-text password to a password hash on that user's next
successful login. Do not expose the Flask development server publicly.
