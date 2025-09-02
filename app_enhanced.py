import streamlit as st
import sqlite3
import tempfile
import os
from datetime import datetime
from fpdf2 import FPDF
import base64
from pdf_generator_enhanced import generate_invoice_pdf_enhanced

# Konfiguration der Streamlit-Seite
st.set_page_config(
    page_title="Glanzwerk Rechnungssystem",
    page_icon="🚗",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# CSS für das Design
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #2d5016 0%, #5a9216 100%);
        color: white;
        padding: 2rem;
        border-radius: 15px;
        text-align: center;
        margin-bottom: 2rem;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
    }
    
    .main-header h1 {
        font-size: 2.5rem;
        margin-bottom: 0.5rem;
        text-shadow: 2px 2px 4px rgba(0, 0, 0, 0.3);
    }
    
    .main-header p {
        font-size: 1.2rem;
        opacity: 0.9;
        margin: 0;
    }
    
    .invoice-preview {
        background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);
        padding: 2rem;
        border-radius: 15px;
        border-left: 5px solid #5a9216;
        margin-top: 2rem;
    }
    
    .discount-badge {
        background: linear-gradient(135deg, #ff6b6b 0%, #ee5a24 100%);
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-weight: bold;
        display: inline-block;
        margin-left: 10px;
    }
    
    .service-item {
        background: #f8f9fa;
        padding: 1rem;
        border-radius: 10px;
        margin-bottom: 0.5rem;
        border-left: 3px solid #5a9216;
    }
    
    .footer {
        text-align: center;
        padding: 1rem;
        color: #6c757d;
        font-size: 0.9rem;
        margin-top: 2rem;
    }
    
    .stButton > button {
        background: linear-gradient(135deg, #5a9216 0%, #2d5016 100%);
        color: white;
        border: none;
        border-radius: 10px;
        padding: 0.75rem 2rem;
        font-size: 1.1rem;
        font-weight: 600;
        width: 100%;
    }
    
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 5px 15px rgba(90, 146, 22, 0.3);
    }
</style>
""", unsafe_allow_html=True)

# Service-Preise
SERVICE_PRICES = {
    'Grundreinigung': 50.0,
    'Intensivreinigung': 80.0,
    'Premium-Wäsche': 120.0,
    'Innenreinigung': 40.0,
    'Außenreinigung': 35.0,
    'Felgenreinigung': 25.0,
    'Wachsbehandlung': 60.0,
    'Polsterreinigung': 45.0
}

def init_db():
    """Initialisiert die SQLite-Datenbank"""
    conn = sqlite3.connect('glanzwerk.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            visit_date TEXT NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        )
    ''')
    conn.commit()
    conn.close()

def add_customer(name):
    """Fügt einen Kunden hinzu oder gibt die ID zurück, falls er bereits existiert"""
    conn = sqlite3.connect('glanzwerk.db')
    c = conn.cursor()
    try:
        c.execute('INSERT INTO customers (name) VALUES (?)', (name,))
        conn.commit()
        return c.lastrowid
    except sqlite3.IntegrityError:
        # Kunde existiert bereits, gib seine ID zurück
        c.execute('SELECT id FROM customers WHERE name = ?', (name,))
        return c.fetchone()[0]
    finally:
        conn.close()

def record_visit(customer_id):
    """Zeichnet einen Besuch auf"""
    conn = sqlite3.connect('glanzwerk.db')
    c = conn.cursor()
    c.execute('INSERT INTO visits (customer_id, visit_date) VALUES (?, DATE(\'now\'))', (customer_id,))
    conn.commit()
    conn.close()

def get_customer_visits(customer_id):
    """Gibt die Anzahl der Besuche eines Kunden zurück"""
    conn = sqlite3.connect('glanzwerk.db')
    c = conn.cursor()
    c.execute('SELECT COUNT(*) FROM visits WHERE customer_id = ?', (customer_id,))
    count = c.fetchone()[0]
    conn.close()
    return count

def create_download_link(file_path, filename):
    """Erstellt einen Download-Link für eine Datei"""
    with open(file_path, "rb") as f:
        bytes_data = f.read()
    b64 = base64.b64encode(bytes_data).decode()
    href = f'<a href="data:application/pdf;base64,{b64}" download="{filename}" style="background: linear-gradient(135deg, #28a745 0%, #20c997 100%); color: white; padding: 15px 30px; text-decoration: none; border-radius: 10px; font-weight: 600; display: inline-block; margin-top: 1rem;">📥 PDF-Rechnung herunterladen</a>'
    return href

def main():
    # Initialisiere Datenbank
    init_db()
    
    # Header
    st.markdown("""
    <div class="main-header">
        <h1>🚗 Glanzwerk Rechnungssystem</h1>
        <p>Professionelle Fahrzeugpflege - Schnelle Rechnungserstellung</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Initialize session state for services
    if 'selected_services' not in st.session_state:
        st.session_state.selected_services = []
    
    # Eingabeformular
    with st.form("invoice_form"):
        st.subheader("📋 Rechnungsdaten eingeben")
        
        col1, col2 = st.columns(2)
        
        with col1:
            customer_name = st.text_input("👤 Kundenname", placeholder="Geben Sie den Kundennamen ein")
        
        with col2:
            vehicle_number = st.text_input("🚙 Fahrzeugnummer / Kennzeichen", placeholder="z.B. NR-AB 1234")
        
        # Service selection section
        st.subheader("🧽 Leistungen auswählen")
        
        # Predefined services
        st.write("**Vordefinierte Leistungen:**")
        col1, col2, col3 = st.columns([3, 1, 1])
        
        with col1:
            selected_service = st.selectbox(
                "Leistung auswählen",
                options=list(SERVICE_PRICES.keys()),
                format_func=lambda x: f"{x} ({SERVICE_PRICES[x]:.2f}€)"
            )
        
        with col2:
            service_quantity = st.number_input("Anzahl", min_value=1, value=1, key="service_qty")
        
        with col3:
            add_service = st.form_submit_button("➕ Hinzufügen", use_container_width=True)
        
        # Custom service section
        st.write("**Benutzerdefinierte Leistung:**")
        col1, col2, col3 = st.columns([3, 1, 1])
        
        with col1:
            custom_service_name = st.text_input("Leistungsbeschreibung", placeholder="z.B. Spezialreinigung")
        
        with col2:
            custom_service_price = st.number_input("Preis (€)", min_value=0.0, value=0.0, step=0.50, key="custom_price")
        
        with col3:
            add_custom_service = st.form_submit_button("➕ Benutzerdefiniert hinzufügen", use_container_width=True)
        
        # Discount section
        st.subheader("💰 Zusätzlicher Rabatt")
        col1, col2 = st.columns(2)
        
        with col1:
            discount_type = st.selectbox("Rabattart", ["Kein Rabatt", "Prozent (%)", "Fester Betrag (€)"])
        
        with col2:
            if discount_type != "Kein Rabatt":
                discount_value = st.number_input(
                    "Rabattwert", 
                    min_value=0.0, 
                    value=0.0, 
                    step=0.50 if discount_type == "Fester Betrag (€)" else 1.0
                )
            else:
                discount_value = 0.0
        
        submitted = st.form_submit_button("📄 Rechnung generieren")
    
    # Handle service addition outside the form
    if add_service and selected_service:
        service_item = {
            'description': selected_service,
            'unit_price': SERVICE_PRICES[selected_service],
            'quantity': service_quantity,
            'total_price': SERVICE_PRICES[selected_service] * service_quantity
        }
        st.session_state.selected_services.append(service_item)
        st.success(f"✅ {selected_service} hinzugefügt!")
    
    if add_custom_service and custom_service_name and custom_service_price > 0:
        service_item = {
            'description': custom_service_name,
            'unit_price': custom_service_price,
            'quantity': 1,
            'total_price': custom_service_price
        }
        st.session_state.selected_services.append(service_item)
        st.success(f"✅ {custom_service_name} hinzugefügt!")
    
    # Display selected services
    if st.session_state.selected_services:
        st.subheader("📋 Ausgewählte Leistungen")
        
        for i, service in enumerate(st.session_state.selected_services):
            col1, col2 = st.columns([4, 1])
            
            with col1:
                st.markdown(f"""
                <div class="service-item">
                    <strong>{service['description']}</strong><br>
                    Anzahl: {service['quantity']} × {service['unit_price']:.2f}€ = {service['total_price']:.2f}€
                </div>
                """, unsafe_allow_html=True)
            
            with col2:
                if st.button("🗑️", key=f"remove_{i}", help="Entfernen"):
                    st.session_state.selected_services.pop(i)
                    st.rerun()
        
        # Clear all services button
        if st.button("🗑️ Alle Leistungen löschen"):
            st.session_state.selected_services = []
            st.rerun()
    
    if submitted and customer_name and vehicle_number and st.session_state.selected_services:
        # Kunde hinzufügen oder abrufen
        customer_id = add_customer(customer_name)
        
        # Besuch aufzeichnen
        record_visit(customer_id)
        
        # Gesamtbesuche für Rabattberechnung abrufen
        total_visits = get_customer_visits(customer_id)
        
        # Preisberechnung
        net_total = sum(service['total_price'] for service in st.session_state.selected_services)
        tax_rate = 0.19
        tax_amount = net_total * tax_rate
        gross_price = net_total + tax_amount
        
        # Stammkundenrabatt (10% nach 5 Besuchen)
        loyalty_discount_applied = total_visits >= 5
        loyalty_discount_amount = 0
        if loyalty_discount_applied:
            loyalty_discount_amount = gross_price * 0.10
        
        # Manueller Rabatt
        manual_discount_amount = 0
        if discount_type == "Prozent (%)":
            manual_discount_amount = gross_price * (discount_value / 100)
        elif discount_type == "Fester Betrag (€)":
            manual_discount_amount = discount_value
        
        total_price = gross_price - loyalty_discount_amount - manual_discount_amount
        
        # Rechnungsdaten für PDF-Generierung speichern
        invoice_data = {
            'customer_name': customer_name,
            'vehicle_number': vehicle_number,
            'services': st.session_state.selected_services,
            'net_total': net_total,
            'tax_amount': tax_amount,
            'gross_price': gross_price,
            'loyalty_discount_applied': loyalty_discount_applied,
            'loyalty_discount_amount': loyalty_discount_amount,
            'manual_discount_type': discount_type,
            'manual_discount_value': discount_value,
            'manual_discount_amount': manual_discount_amount,
            'total_price': total_price,
            'total_visits': total_visits
        }
        
        # Rechnungsvorschau anzeigen
        st.markdown("""
        <div class="invoice-preview">
            <h2>📋 Rechnungsvorschau</h2>
        </div>
        """, unsafe_allow_html=True)
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write(f"**Kunde:** {customer_name}")
            st.write(f"**Fahrzeug:** {vehicle_number}")
            st.write(f"**Anzahl Leistungen:** {len(st.session_state.selected_services)}")
        
        with col2:
            st.write(f"**Nettobetrag:** {net_total:.2f}€")
            st.write(f"**MwSt (19%):** {tax_amount:.2f}€")
            st.write(f"**Bruttobetrag:** {gross_price:.2f}€")
        
        # Rabatte anzeigen
        if loyalty_discount_applied:
            st.markdown(f"**Stammkundenrabatt:** -{loyalty_discount_amount:.2f}€ <span class='discount-badge'>🎉 10% Rabatt!</span>", unsafe_allow_html=True)
        
        if manual_discount_amount > 0:
            discount_text = f"{discount_value}%" if discount_type == "Prozent (%)" else f"{discount_value:.2f}€"
            st.markdown(f"**Zusätzlicher Rabatt ({discount_text}):** -{manual_discount_amount:.2f}€")
        
        st.markdown(f"### **Gesamtbetrag: {total_price:.2f}€**")
        
        if loyalty_discount_applied:
            st.success(f"🎊 Herzlichen Glückwunsch! Sie sind Stammkunde mit {total_visits} Besuchen und erhalten 10% Rabatt!")
        
        # PDF generieren mit neuem Design
        pdf_path = generate_invoice_pdf_enhanced(invoice_data)
        filename = f"Rechnung_{customer_name.replace(' ', '_')}.pdf"
        
        # Download-Link erstellen
        download_link = create_download_link(pdf_path, filename)
        st.markdown(download_link, unsafe_allow_html=True)
        
        # Temporäre Datei nach dem Download löschen
        if os.path.exists(pdf_path):
            os.unlink(pdf_path)
    
    elif submitted:
        if not customer_name or not vehicle_number:
            st.error("Bitte füllen Sie alle Pflichtfelder aus!")
        elif not st.session_state.selected_services:
            st.error("Bitte wählen Sie mindestens eine Leistung aus!")
    
    # Footer
    st.markdown("""
    <div class="footer">
        <p>💻 Entwickelt von <strong>Mazen Design</strong> | Glanzwerk Rheinland - Krasnaer Str. 1, 56566 Neuwied</p>
    </div>
    """, unsafe_allow_html=True)

if __name__ == "__main__":
    main()

