from flask import Flask, render_template, request, send_file, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from reportlab.pdfgen import canvas
import io
from datetime import datetime
from supabase import create_client, Client

app = Flask(__name__)
app.secret_key = 'ase_secret_key_2026' # Login session ke liye

# Supabase Credentials
SUPABASE_URL = "https://iutwjeoldfqejoazsurq.supabase.co"
SUPABASE_KEY = "sb_publishable_cusKqjHnXeRDYtM-2kmEQQ_RbtVwwB4"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Flask-Login Setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, id):
        self.id = id

@login_manager.user_loader
def load_user(user_id):
    return User(user_id)

# ==========================================
# ROUTES
# ==========================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # Simple Login (Aap apna email/pass set kar sakte hain)
        if request.form['password'] == 'ase12345': 
            user = User(1)
            login_user(user)
            return redirect(url_for('home'))
        flash('Invalid Password!')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def home():
    return render_template('index.html')

@app.route('/generate')
@login_required
def generate():
    # Cloud se latest DC Number fetch karna
    res = supabase.table("settings").select("last_dc_number").eq("id", "challan_settings").execute()
    next_dc = (res.data[0]['last_dc_number'] + 1) if res.data else 1
    return render_template('generate.html', next_dc=next_dc)

@app.route('/summary')
@login_required
def summary():
    res = supabase.table("challans").select("*").order("dc_no", desc=True).execute()
    return render_template('summary.html', challans=res.data)

@app.route('/delete/<dc_no>', methods=['POST'])
@login_required
def delete_challan(dc_no):
    supabase.table("challans").delete().eq("dc_no", dc_no).execute()
    return {"success": True}

@app.route('/generate_pdf', methods=['POST'])
@login_required
def generate_pdf():
    data = request.json
    client_name = data.get('client_name', '').upper()
    dc_no = data.get('dc_no', 'ASE-000').upper()
    po_no = data.get('po_no', 'N/A').upper()
    items = data.get('items', [])
    raw_date = data.get('date', '')
    issued_by = data.get('issued_by', '').upper()
    formatted_date = datetime.strptime(raw_date, "%Y-%m-%d").strftime("%d-%b-%Y").upper()

    # Cloud Database Update
    supabase.table("challans").insert({"dc_no": dc_no, "date": formatted_date, "client_name": client_name, "po_no": po_no}).execute()
    
    # Update Settings Table
    num_part = int(dc_no.split('-')[1])
    supabase.table("settings").update({"last_dc_number": num_part}).eq("id", "challan_settings").execute()

    # PDF Logic (Same as before)
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.setLineWidth(0.5)
    
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawCentredString(300, 690, "DELIVERY CHALLAN")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(400, 660, f"DATE: {formatted_date}")
    pdf.drawString(400, 640, f"DC # {dc_no}")
    pdf.drawString(400, 620, f"PO # {po_no}")
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(50, 640, client_name)

    # TABLE DRAWING
    y_position = 570
    pdf.line(50, y_position + 25, 550, y_position + 25)
    pdf.line(50, y_position, 550, y_position)
    
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawCentredString(75, y_position + 8, "SR. NO")
    pdf.drawString(110, y_position + 8, "ITEM DESCRIPTION")
    pdf.drawCentredString(415, y_position + 8, "UOM")
    pdf.drawCentredString(500, y_position + 8, "QUANTITY")

    y_pos = y_position - 25
    total_qty = 0
    for i, item in enumerate(items):
        qty = float(item['quantity'])
        total_qty += qty
        pdf.drawCentredString(75, y_pos + 8, str(i + 1))
        pdf.drawString(110, y_pos + 8, item['description'].upper())
        pdf.drawCentredString(415, y_pos + 8, item['uom'].upper())
        pdf.drawCentredString(500, y_pos + 8, str(int(qty)))
        pdf.line(50, y_pos, 550, y_pos)
        y_pos -= 25

    # Footer
    pdf.drawString(290, y_pos + 8, "TOTAL QUANTITY:")
    pdf.drawCentredString(500, y_pos + 8, str(int(total_qty)))
    pdf.drawString(50, y_pos - 80, f"ISSUED BY: {issued_by}")
    
    pdf.save()
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name=f"{dc_no}.pdf", mimetype='application/pdf')

if __name__ == '__main__':
    app.run(debug=True, port=8080)