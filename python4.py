import pandas as pd
import numpy as np
import os
import io
import base64
from sklearn.linear_model import LinearRegression
import plotly.express as px

# Web Dashboard
import dash
from dash import dcc, html, Input, Output, State
import dash_bootstrap_components as dbc

# --- CONFIGURATION ---
BASE_PATH = r"C:\Users\rosha\OneDrive\Desktop\final\data"

FILE_LIST = {
    'vi': os.path.join(BASE_PATH, 'vendor_invoice.csv'),
    'bi': os.path.join(BASE_PATH, 'begin_inventory.csv'),
    'ei': os.path.join(BASE_PATH, 'end_inventory.csv'),
    'pp': os.path.join(BASE_PATH, 'purchase_prices.csv')
}

app = dash.Dash(
    __name__, 
    external_stylesheets=[dbc.themes.CYBORG, dbc.icons.BOOTSTRAP],
    suppress_callback_exceptions=True
)
app.title = "Retail Intelligence | Neural Hub"

# --- CUSTOM STYLES FOR NEON INTERFACE ---
glow_style = {
    "border": "1px solid rgba(0, 212, 255, 0.3)",
    "boxShadow": "0px 0px 15px rgba(0, 212, 255, 0.1)",
    "borderRa dius": "15px",
    "backgroundColor": "#0d1117",
    "marginBottom": "20px"
}

def make_neon_kpi(title, value, icon, color_hex):
    return dbc.Col(html.Div([
        html.Div([
            html.Div([
                html.P(title, className="text-muted mb-1", style={"fontSize": "0.9rem"}),
                html.H2(value, className="text-white fw-bold mb-0"),
            ]),
            html.Div([
                html.I(className=f"bi bi-{icon}", style={"fontSize": "2.5rem", "color": color_hex})
            ])
        ], className="d-flex justify-content-between align-items-center p-3")
    ], style={**glow_style, "border": f"1px solid {color_hex}44", "boxShadow": f"0px 0px 10px {color_hex}22"}), lg=3, md=6)

# --- DATA PROCESSING LOGIC ---
def process_data_logic(vi, bi, ei, pp):
    vi['InvoiceDate'] = pd.to_datetime(vi['InvoiceDate'])
    vi['PODate'] = pd.to_datetime(vi['PODate'])
    vi['LeadTime'] = (vi['InvoiceDate'] - vi['PODate']).dt.days
    
    pp['Margin'] = (pp['Price'] - pp['PurchasePrice']) / pp['Price'].replace(0, np.nan)
    pp['Margin'] = pp['Margin'].replace([np.inf, -np.inf], 0).fillna(0)
    
    b_stock = bi.groupby('Description')['onHand'].sum()
    e_stock = ei.groupby('Description')['onHand'].sum()
    stock_flux = pd.DataFrame({'Begin': b_stock, 'End': e_stock}).fillna(0).reset_index()
    stock_flux['Change'] = stock_flux['End'] - stock_flux['Begin']
    
    return vi, bi, ei, pp, stock_flux

# --- MAIN LAYOUT ---
app.layout = dbc.Container(fluid=True, children=[
    dcc.Store(id='stored-vi-data', storage_type='memory'),
    dcc.Interval(id='auto-sync', interval=60000), 
    
    # Header
    dbc.Row([
        dbc.Col([
            html.Div([
                html.Div([
                    html.H1([html.I(className="bi bi-lightning-fill me-2"), "RETAIL INTELLIGENCE COMMAND"], 
                            style={"color": "#00d4ff", "fontWeight": "900", "letterSpacing": "1px"}),
                    dcc.Upload(
                        id='upload-data',
                        children=html.Div(["Upload Vendor Invoice CSV ", html.I(className="bi bi-cloud-arrow-up-fill ms-2")]),
                        style={
                            'width': '280px', 'height': '45px', 'lineHeight': '45px',
                            'border': '1px dashed #00d4ff', 'borderRadius': '10px', 'textAlign': 'center', 'cursor': 'pointer'
                        },
                        className="text-info"
                    ),
                ], className="d-flex justify-content-between align-items-center mt-3"),
                html.P([
                    f"SYSTEM PATH: {BASE_PATH} → ", 
                    html.Span("ACTIVE FILE: Local Data", id="status-text", className="text-success fw-bold")
                ], className="text-muted small")
            ], className="px-3")
        ])
    ], className="mb-4"),

    html.Div(id='dashboard-content')
], style={"backgroundColor": "#080b10", "minHeight": "100vh", "padding": "20px"})

# --- CALLBACK: PROCESS FILE UPLOAD ---
@app.callback(
    [Output('stored-vi-data', 'data'),
     Output('status-text', 'children'),
     Output('status-text', 'className')],
    Input('upload-data', 'contents'),
    State('upload-data', 'filename'),
    prevent_initial_call=True
)
def handle_upload(contents, filename):
    if contents is None:
        return dash.no_update, "ACTIVE FILE: Local Data", "text-success fw-bold"
    
    content_type, content_string = contents.split(',')
    decoded = base64.b64decode(content_string)
    
    try:
        if 'csv' in filename:
            df = pd.read_csv(io.StringIO(decoded.decode('utf-8')))
            return df.to_dict('records'), f"ACTIVE FILE: {filename}", "text-info fw-bold"
        else:
            return None, "Error: Upload CSV only", "text-danger fw-bold"
    except Exception as e:
        return None, f"Error: {str(e)}", "text-danger fw-bold"

# --- CALLBACK: DASHBOARD CONTENT ---
@app.callback(
    Output('dashboard-content', 'children'),
    [Input('auto-sync', 'n_intervals'), Input('stored-vi-data', 'data')]
)
def refresh_dashboard(n, uploaded_json):
    try:
        bi = pd.read_csv(FILE_LIST['bi'])
        ei = pd.read_csv(FILE_LIST['ei'])
        pp = pd.read_csv(FILE_LIST['pp'])
        
        # Use uploaded data if it exists, else use local CSV
        vi = pd.DataFrame(uploaded_json) if uploaded_json else pd.read_csv(FILE_LIST['vi'])
        
        vi, bi, ei, pp, flux = process_data_logic(vi, bi, ei, pp)
        
        total_spend = vi['Dollars'].sum()
        avg_margin = pp['Margin'].mean() * 100
        total_inventory = ei['onHand'].sum()
        avg_lead = vi['LeadTime'].mean()
    except Exception as e:
        return dbc.Alert(f"Connection Error: {str(e)}", color="danger")

    # Graphs
    vi_trend = vi.groupby('InvoiceDate')['Dollars'].sum().reset_index()
    fig_line = px.area(vi_trend, x='InvoiceDate', y='Dollars', template='plotly_dark')
    fig_line.update_traces(line_color='#00d4ff', fillcolor='rgba(0, 212, 255, 0.1)')
    fig_line.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', margin=dict(l=10, r=10, t=10, b=10))

    top_movers = flux.sort_values('Change', ascending=False).head(10)
    fig_bar = px.bar(top_movers, x='Description', y='Change', template='plotly_dark', color_discrete_sequence=['#00ff88'])
    fig_bar.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')

    return html.Div([
        dbc.Row([
            make_neon_kpi("Total Procurement", f"${total_spend/1e6:.1f}M", "currency-dollar", "#00ff88"),
            make_neon_kpi("Avg Gross Margin", f"{avg_margin:.1f}%", "percent", "#ffaa00"),
            make_neon_kpi("Current Stock", f"{total_inventory:,.0f}", "box-seam", "#00d4ff"),
            make_neon_kpi("Avg Lead Time", f"{avg_lead:.1f} Days", "clock-history", "#5588ff"),
        ]),

        dbc.Row([
            dbc.Col(html.Div([
                html.P("Spend Velocity", className="text-white px-3 pt-3 fw-bold"),
                dcc.Graph(figure=fig_line, style={"height": "350px"})
            ], style=glow_style), lg=8),

            dbc.Col(html.Div([
                html.P("ML Logistics Predictor", className="text-white px-3 pt-3 fw-bold"),
                html.Div([
                    dbc.Row([
                        dbc.Col([
                            html.Label("Anticipated Order ($)", className="small text-muted"),
                            dbc.Input(id='pred-val', type='number', value=5000, className="bg-transparent text-white border-secondary mb-3"),
                        ]),
                        dbc.Col([
                            html.Label("Anticipated Quantity", className="small text-muted"),
                            dbc.Input(id='pred-qty', type='number', value=100, className="bg-transparent text-white border-secondary"),
                        ]),
                    ]),
                    html.Div([
                        html.P("Predicted Freight (Using Active Data)", className="small text-info mb-1"),
                        html.H2(id='pred-output', className="text-white fw-bold mb-0")
                    ], className="text-center p-4 mt-4", style={"border": "1px solid #00d4ff44", "borderRadius": "10px", "background": "rgba(0, 212, 255, 0.05)"})
                ], className="p-3")
            ], style=glow_style), lg=4),
        ]),

        dbc.Row([
            dbc.Col(html.Div([
                html.P("Top Stock Gains (Units)", className="text-white text-center pt-3 fw-bold"),
                dcc.Graph(figure=fig_bar, style={"height": "300px"})
            ], style=glow_style), width=12)
        ])
    ])

# --- CALLBACK: ML PREDICTION ---
@app.callback(
    Output('pred-output', 'children'),
    [Input('pred-val', 'value'), Input('pred-qty', 'value'), Input('stored-vi-data', 'data')]
)
def predict_freight(val, qty, uploaded_json):
    if val is None or qty is None: return "$0.00"
    try:
        vi = pd.DataFrame(uploaded_json) if uploaded_json else pd.read_csv(FILE_LIST['vi'])
        model = LinearRegression().fit(vi[['Dollars', 'Quantity']].fillna(0).values, vi['Freight'].fillna(0).values)
        res = model.predict([[val, qty]])[0]
        return f"${max(0, res):,.2f}"
    except:
        return "$0.00"

if __name__ == '__main__':
    app.run(debug=True, port=8070)