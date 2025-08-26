from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date
import calendar
import os

app = Flask(__name__)
app.secret_key = "budget_manager_secret_key_2025"

# SQLite en archivo local
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///budget.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# -------------------- MODELOS --------------------
class Category(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True)
    type = db.Column(db.String(10), nullable=False)  # 'income' | 'expense'
    color = db.Column(db.String(9), nullable=False, default="#3B82F6")  # HEX
    icon = db.Column(db.String(8), nullable=False, default="💰")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Transaction(db.Model):
    __tablename__ = "transactions"
    id = db.Column(db.Integer, primary_key=True)
    description = db.Column(db.String(200), nullable=False)
    amount = db.Column(db.Numeric(10,2), nullable=False)
    type = db.Column(db.String(10), nullable=False)  # 'income' | 'expense'
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    transaction_date = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    category = db.relationship("Category")

# -------------------- DB INIT --------------------
def init_db_with_defaults():
    db.create_all()
    if Category.query.count() == 0:
        defaults = [
            # Gastos
            ("Alimentación","expense","#EF4444","🍔"),
            ("Transporte","expense","#F59E0B","🚗"),
            ("Vivienda","expense","#10B981","🏠"),
            ("Salud","expense","#EC4899","🏥"),
            ("Entretenimiento","expense","#8B5CF6","🎮"),
            ("Ropa","expense","#06B6D4","👕"),
            ("Educación","expense","#84CC16","📚"),
            ("Otros Gastos","expense","#6B7280","📦"),
            # Ingresos
            ("Salario","income","#22C55E","💼"),
            ("Inversiones","income","#F59E0B","📈"),
            ("Otros Ingresos","income","#8B5CF6","💎"),
        ]
        for name, t, color, icon in defaults:
            db.session.add(Category(name=name, type=t, color=color, icon=icon))
        db.session.commit()

# -------------------- HELPERS --------------------
def month_year_params():
    try:
        month = int(request.args.get("month", date.today().month))
        year = int(request.args.get("year", date.today().year))
    except:
        month, year = date.today().month, date.today().year
    return month, year

def month_choices():
    return [(i, calendar.month_name[i]) for i in range(1,13)]

# -------------------- RUTAS --------------------
@app.route("/")
def dashboard():
    month, year = month_year_params()
    start = date(year, month, 1)
    if month == 12:
        end = date(year+1, 1, 1)
    else:
        end = date(year, month+1, 1)

    txs = Transaction.query.filter(Transaction.transaction_date >= start,
                                   Transaction.transaction_date < end).order_by(Transaction.transaction_date.desc(), Transaction.created_at.desc()).all()
    categories = Category.query.order_by(Category.type, Category.name).all()

    total_income = sum(float(t.amount) for t in txs if t.type == "income")
    total_expense = sum(float(t.amount) for t in txs if t.type == "expense")
    balance = total_income - total_expense

    # Sumas por categoría (gastos)
    expense_by_cat = {}
    income_by_cat = {}
    for t in txs:
        key = t.category.name
        if t.type == "expense":
            expense_by_cat[key] = expense_by_cat.get(key, 0) + float(t.amount)
        else:
            income_by_cat[key] = income_by_cat.get(key, 0) + float(t.amount)

    # Datos para Chart.js
    expense_labels = list(expense_by_cat.keys())
    expense_values = [expense_by_cat[k] for k in expense_labels]

    income_labels = list(income_by_cat.keys())
    income_values = [income_by_cat[k] for k in income_labels]

    return render_template(
        "index.html",
        month=month, year=year,
        month_name=calendar.month_name[month],
        month_choices=month_choices(),
        total_income=total_income,
        total_expense=total_expense,
        balance=balance,
        txs=txs,
        categories=categories,
        expense_labels=expense_labels,
        expense_values=expense_values,
        income_labels=income_labels,
        income_values=income_values
    )

@app.route("/movimientos")
def movimientos():
    month, year = month_year_params()
    start = date(year, month, 1)
    if month == 12:
        end = date(year+1, 1, 1)
    else:
        end = date(year, month+1, 1)

    txs = Transaction.query.filter(Transaction.transaction_date >= start,
                                   Transaction.transaction_date < end).order_by(Transaction.transaction_date.desc(), Transaction.created_at.desc()).all()
    categories = Category.query.order_by(Category.type, Category.name).all()
    return render_template("movimientos.html",
                           month=month, year=year, month_name=calendar.month_name[month],
                           month_choices=month_choices(),
                           txs=txs, categories=categories)

@app.route("/nuevo", methods=["POST"])
def nuevo():
    description = request.form.get("description").strip()
    amount = float(request.form.get("amount"))
    ttype = request.form.get("type")
    category_id = int(request.form.get("category_id"))
    date_str = request.form.get("transaction_date")
    tdate = datetime.strptime(date_str, "%Y-%m-%d").date()
    tx = Transaction(description=description, amount=amount, type=ttype,
                     category_id=category_id, transaction_date=tdate)
    db.session.add(tx)
    db.session.commit()
    flash("Movimiento añadido ✅", "success")
    return redirect(request.referrer or url_for("dashboard"))

@app.route("/editar/<int:tx_id>", methods=["GET","POST"])
def editar(tx_id):
    tx = Transaction.query.get_or_404(tx_id)
    categories = Category.query.order_by(Category.type, Category.name).all()
    if request.method == "POST":
        tx.description = request.form.get("description").strip()
        tx.amount = float(request.form.get("amount"))
        tx.type = request.form.get("type")
        tx.category_id = int(request.form.get("category_id"))
        date_str = request.form.get("transaction_date")
        tx.transaction_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        db.session.commit()
        flash("Movimiento actualizado ✏️", "success")
        return redirect(url_for("movimientos", month=tx.transaction_date.month, year=tx.transaction_date.year))
    return render_template("editar.html", tx=tx, categories=categories)

@app.route("/eliminar/<int:tx_id>", methods=["POST"])
def eliminar(tx_id):
    tx = Transaction.query.get_or_404(tx_id)
    month, year = tx.transaction_date.month, tx.transaction_date.year
    db.session.delete(tx)
    db.session.commit()
    flash("Movimiento eliminado 🗑️", "info")
    return redirect(url_for("movimientos", month=month, year=year))

# --------------- HOOK DE INICIO ---------------
@app.before_first_request
def setup():
    init_db_with_defaults()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
