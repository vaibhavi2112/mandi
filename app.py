from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import random
import os
import math
import json
from werkzeug.utils import secure_filename
from functools import wraps

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-this'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///farmer_market.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)

# Create directories
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('static/audio', exist_ok=True)

db = SQLAlchemy(app)

# ==================== DATABASE MODELS ====================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    mobile = db.Column(db.String(15), unique=True, nullable=False)
    user_type = db.Column(db.String(20))  # 'farmer' or 'dealer'
    state = db.Column(db.String(50))
    district = db.Column(db.String(50))
    village = db.Column(db.String(100))
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    location_updated_at = db.Column(db.DateTime, default=datetime.utcnow)
    language = db.Column(db.String(10), default='mr')
    profile_photo = db.Column(db.String(200), default='default.jpg')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Crop(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    name_mr = db.Column(db.String(50))
    name_hi = db.Column(db.String(50))
    category = db.Column(db.String(50))
    min_price = db.Column(db.Float)
    max_price = db.Column(db.Float)
    image = db.Column(db.String(200))
    season = db.Column(db.String(50))
    icon = db.Column(db.String(50), default='fa-seedling')

class Variety(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    crop_id = db.Column(db.Integer, db.ForeignKey('crop.id'))
    name = db.Column(db.String(100))
    name_mr = db.Column(db.String(100))
    name_hi = db.Column(db.String(100))
    quality_score = db.Column(db.Float)
    maturity_days = db.Column(db.Integer)
    season = db.Column(db.String(50))
    water_requirement = db.Column(db.String(50))

class CropListing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    crop_id = db.Column(db.Integer, db.ForeignKey('crop.id'))
    variety_id = db.Column(db.Integer, db.ForeignKey('variety.id'))
    quantity = db.Column(db.Float)
    quantity_unit = db.Column(db.String(20))
    price = db.Column(db.Float)
    description = db.Column(db.Text)
    image_path = db.Column(db.String(200))
    quality_score = db.Column(db.Float)
    contact_no = db.Column(db.String(15))
    address = db.Column(db.Text)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    status = db.Column(db.String(20), default='available')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expiry_date = db.Column(db.DateTime)

class Mandi(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    name_mr = db.Column(db.String(100))
    name_hi = db.Column(db.String(100))
    state = db.Column(db.String(50))
    district = db.Column(db.String(50))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    address = db.Column(db.String(200))
    phone = db.Column(db.String(15))
    opening_time = db.Column(db.String(50))
    facilities = db.Column(db.Text)
    transport_cost_per_km = db.Column(db.Float, default=50)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class PriceHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    crop_id = db.Column(db.Integer, db.ForeignKey('crop.id'))
    variety_id = db.Column(db.Integer, db.ForeignKey('variety.id'))
    mandi_id = db.Column(db.Integer, db.ForeignKey('mandi.id'))
    price = db.Column(db.Float)
    date = db.Column(db.DateTime, default=datetime.utcnow)

class WeatherAlert(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    district = db.Column(db.String(50))
    alert_type = db.Column(db.String(50))
    message = db.Column(db.String(200))
    severity = db.Column(db.String(20))
    start_date = db.Column(db.DateTime)
    end_date = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ==================== CONTEXT PROCESSORS ====================

@app.context_processor
def inject_language():
    if 'language' not in session:
        session['language'] = 'mr'
    return dict(current_language=session['language'])

@app.context_processor
def inject_user():
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        return dict(current_user=user)
    return dict(current_user=None)

# ==================== DECORATORS ====================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def farmer_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('user_type') != 'farmer':
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def dealer_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('user_type') != 'dealer':
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# ==================== HELPER FUNCTIONS ====================

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two points in kilometers"""
    if not all([lat1, lon1, lat2, lon2]):
        return None
        
    R = 6371
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)
    
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    
    a = math.sin(dlat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c

def get_price_prediction(crop_id, variety_id, mandi_id):
    crop = Crop.query.get(crop_id)
    variety = Variety.query.get(variety_id)
    
    if not crop or not variety:
        return None
    
    base_price = (crop.min_price + crop.max_price) / 2
    quality_factor = variety.quality_score / 100
    adjusted_price = base_price * (0.8 + 0.4 * quality_factor)
    
    history_week = PriceHistory.query.filter_by(
        crop_id=crop_id, variety_id=variety_id, mandi_id=mandi_id
    ).order_by(PriceHistory.date.desc()).limit(7).all()
    
    history_month = PriceHistory.query.filter_by(
        crop_id=crop_id, variety_id=variety_id, mandi_id=mandi_id
    ).filter(PriceHistory.date >= datetime.now() - timedelta(days=30)
    ).order_by(PriceHistory.date.desc()).all()
    
    if history_week:
        recent_prices = [h.price for h in history_week]
        avg_price = sum(recent_prices) / len(recent_prices)
        adjusted_price = (adjusted_price + avg_price) / 2
    
    trend = random.choice(['up', 'down', 'stable'])
    predictions = []
    current = adjusted_price
    
    for i in range(3):
        if trend == 'up':
            change = random.uniform(0.01, 0.06)
        elif trend == 'down':
            change = random.uniform(-0.06, -0.01)
        else:
            change = random.uniform(-0.02, 0.02)
        
        current = current * (1 + change)
        predictions.append(round(current, 2))
    
    historical_week = []
    dates_week = []
    
    for i in range(6, -1, -1):
        date = (datetime.now() - timedelta(days=i)).strftime('%d %b')
        dates_week.append(date)
        
        if history_week and i < len(history_week):
            historical_week.append(history_week[i].price)
        else:
            historical_week.append(round(adjusted_price * (1 + random.uniform(-0.1, 0.1)), 2))
    
    historical_month = []
    dates_month = []
    
    for i in range(29, -1, -1):
        date = (datetime.now() - timedelta(days=i)).strftime('%d %b')
        dates_month.append(date)
        
        day_price = None
        for h in history_month:
            if h.date.date() == (datetime.now() - timedelta(days=i)).date():
                day_price = h.price
                break
        
        if day_price:
            historical_month.append(day_price)
        else:
            historical_month.append(round(adjusted_price * (1 + random.uniform(-0.15, 0.15)), 2))
    
    week_avg = sum(historical_week) / len(historical_week)
    month_avg = sum(historical_month) / len(historical_month)
    week_change = ((historical_week[-1] - historical_week[0]) / historical_week[0]) * 100 if historical_week[0] != 0 else 0
    month_change = ((historical_month[-1] - historical_month[0]) / historical_month[0]) * 100 if historical_month[0] != 0 else 0
    
    return {
        'today': round(adjusted_price, 2),
        'day1': predictions[0],
        'day2': predictions[1],
        'day3': predictions[2],
        'trend': trend,
        'historical_week': historical_week,
        'dates_week': dates_week,
        'historical_month': historical_month,
        'dates_month': dates_month,
        'quality_factor': round(quality_factor, 2),
        'week_avg': round(week_avg, 2),
        'month_avg': round(month_avg, 2),
        'week_change': round(week_change, 2),
        'month_change': round(month_change, 2)
    }

def get_sell_wait_indicator(predictions):
    today = predictions['today']
    day3 = predictions['day3']
    change_percent = ((day3 - today) / today) * 100
    
    if change_percent > 5:
        return {
            'action': 'WAIT', 'color': 'warning',
            'message': 'भाव वाढण्याची शक्यता, २-३ दिवस थांबा',
            'icon': 'fa-clock'
        }
    elif change_percent < -5:
        return {
            'action': 'SELL NOW', 'color': 'success',
            'message': 'भाव घटू शकतो, आजच विक्री करा',
            'icon': 'fa-check-circle'
        }
    else:
        return {
            'action': 'HOLD', 'color': 'info',
            'message': 'बाजार स्थिर आहे, धरून ठेवा',
            'icon': 'fa-balance-scale'
        }

def calculate_mandi_profit(mandi, crop_id, variety_id, quantity, user_lat, user_lon):
    distance = haversine_distance(user_lat, user_lon, mandi.latitude, mandi.longitude)
    if not distance:
        return None
    
    crop = Crop.query.get(crop_id)
    variety = Variety.query.get(variety_id)
    
    base_price = (crop.min_price + crop.max_price) / 2
    quality_factor = variety.quality_score / 100
    estimated_price = base_price * (0.8 + 0.4 * quality_factor)
    
    if distance < 10:
        price_factor = 1.0
    elif distance < 50:
        price_factor = 0.95
    else:
        price_factor = 0.90
    
    final_price = estimated_price * price_factor
    transport_cost = distance * mandi.transport_cost_per_km
    total_value = quantity * final_price
    net_profit = total_value - transport_cost
    profit_margin = (net_profit / total_value * 100) if total_value > 0 else 0
    
    return {
        'mandi_id': mandi.id, 'mandi_name': mandi.name_mr,
        'distance': round(distance, 1), 'estimated_price': round(final_price, 2),
        'transport_cost': round(transport_cost, 2), 'total_value': round(total_value, 2),
        'net_profit': round(net_profit, 2), 'profit_margin': round(profit_margin, 1),
        'address': mandi.address, 'phone': mandi.phone,
        'latitude': mandi.latitude, 'longitude': mandi.longitude
    }

def find_nearby_mandis(user_lat, user_lon, radius_km=100):
    mandis = Mandi.query.all()
    nearby = []
    
    for mandi in mandis:
        distance = haversine_distance(user_lat, user_lon, mandi.latitude, mandi.longitude)
        if distance and distance <= radius_km:
            nearby.append({'mandi': mandi, 'distance': round(distance, 1)})
    
    nearby.sort(key=lambda x: x['distance'])
    return nearby

def get_weather_alerts(district):
    alerts = WeatherAlert.query.filter_by(district=district).all()
    return [{
        'type': a.alert_type, 'message': a.message, 'severity': a.severity,
        'start': a.start_date.strftime('%d %b'), 'end': a.end_date.strftime('%d %b')
    } for a in alerts]

# ==================== ROUTES ====================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        mobile = request.form['mobile']
        user_type = request.form['user_type']
        
        user = User.query.filter_by(mobile=mobile, user_type=user_type).first()
        
        if user:
            session['user_id'] = user.id
            session['user_name'] = user.name
            session['user_type'] = user.user_type
            session['language'] = user.language
            session.permanent = True
            
            if user.user_type == 'farmer':
                return redirect(url_for('home'))
            else:
                return redirect(url_for('dealer_dashboard'))
        else:
            return render_template('login.html', error='User not found. Please register first.')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        mobile = request.form['mobile']
        user_type = request.form['user_type']
        state = request.form['state']
        district = request.form['district']
        village = request.form.get('village', '')
        latitude = request.form.get('latitude')
        longitude = request.form.get('longitude')
        
        existing = User.query.filter_by(mobile=mobile).first()
        if existing:
            return render_template('register.html', error='Mobile number already registered. Please login.')
        
        user = User(
            name=name, mobile=mobile, user_type=user_type,
            state=state, district=district, village=village, language='mr',
            latitude=float(latitude) if latitude else None,
            longitude=float(longitude) if longitude else None
        )
        db.session.add(user)
        db.session.commit()
        
        session['user_id'] = user.id
        session['user_name'] = user.name
        session['user_type'] = user.user_type
        session.permanent = True
        
        if user.user_type == 'farmer':
            return redirect(url_for('home'))
        else:
            return redirect(url_for('dealer_dashboard'))
    
    return render_template('register.html')

@app.route('/update_location', methods=['POST'])
@login_required
def update_location():
    data = request.json
    user = User.query.get(session['user_id'])
    user.latitude = data['latitude']
    user.longitude = data['longitude']
    user.location_updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'success': True})

@app.route('/home')
@farmer_required
def home():
    crops = Crop.query.all()
    user = User.query.get(session['user_id'])
    weather_alerts = get_weather_alerts(user.district)
    
    return render_template('home.html', crops=crops, weather_alerts=weather_alerts)

@app.route('/get_varieties/<int:crop_id>')
def get_varieties(crop_id):
    varieties = Variety.query.filter_by(crop_id=crop_id).all()
    lang = session.get('language', 'mr')
    
    result = []
    for v in varieties:
        if lang == 'mr':
            name = v.name_mr
        elif lang == 'hi':
            name = v.name_hi
        else:
            name = v.name
        
        result.append({
            'id': v.id, 'name': name, 'quality': v.quality_score,
            'season': v.season, 'maturity_days': v.maturity_days,
            'water_requirement': v.water_requirement
        })
    
    return jsonify(result)

@app.route('/get_price_data')
@login_required
def get_price_data():
    crop_id = request.args.get('crop_id', type=int)
    variety_id = request.args.get('variety_id', type=int)
    
    if not crop_id or not variety_id:
        return jsonify({'error': 'Please select crop and variety'})
    
    user = User.query.get(session['user_id'])
    
    if user.latitude and user.longitude:
        nearby = find_nearby_mandis(user.latitude, user.longitude, radius_km=50)
        if nearby:
            mandi = nearby[0]['mandi']
        else:
            mandi = Mandi.query.first()
    else:
        mandi = Mandi.query.filter_by(district=user.district).first()
        if not mandi:
            mandi = Mandi.query.first()
    
    predictions = get_price_prediction(crop_id, variety_id, mandi.id)
    indicator = get_sell_wait_indicator(predictions)
    
    return jsonify({
        'today': predictions['today'], 'day1': predictions['day1'],
        'day2': predictions['day2'], 'day3': predictions['day3'],
        'trend': predictions['trend'], 'indicator': indicator,
        'historical_week': predictions['historical_week'], 'dates_week': predictions['dates_week'],
        'historical_month': predictions['historical_month'], 'dates_month': predictions['dates_month'],
        'quality_factor': predictions['quality_factor'],
        'week_avg': predictions['week_avg'], 'month_avg': predictions['month_avg'],
        'week_change': predictions['week_change'], 'month_change': predictions['month_change']
    })

@app.route('/farmer_support')
@login_required
def farmer_support():
    crops = Crop.query.all()
    listings = CropListing.query.filter_by(status='available').order_by(CropListing.created_at.desc()).all()
    
    data = []
    current_user = User.query.get(session['user_id'])
    
    for listing in listings:
        farmer = User.query.get(listing.farmer_id)
        crop = Crop.query.get(listing.crop_id)
        variety = Variety.query.get(listing.variety_id)
        
        lang = session.get('language', 'mr')
        if lang == 'mr':
            crop_name = crop.name_mr
            variety_name = variety.name_mr if variety else ''
        elif lang == 'hi':
            crop_name = crop.name_hi
            variety_name = variety.name_hi if variety else ''
        else:
            crop_name = crop.name
            variety_name = variety.name if variety else ''
        
        distance = None
        if (current_user.latitude and current_user.longitude and 
            listing.latitude and listing.longitude):
            distance = haversine_distance(
                current_user.latitude, current_user.longitude,
                listing.latitude, listing.longitude
            )
        
        data.append({
            'id': listing.id, 'farmer_name': farmer.name, 'contact': farmer.mobile,
            'crop': crop_name, 'crop_id': crop.id, 'variety': variety_name,
            'variety_id': variety.id if variety else None, 'quantity': listing.quantity,
            'unit': listing.quantity_unit, 'price': listing.price,
            'quality': listing.quality_score, 'image': listing.image_path,
            'address': listing.address, 'description': listing.description,
            'distance': round(distance, 1) if distance else None,
            'latitude': listing.latitude, 'longitude': listing.longitude,
            'created_at': listing.created_at.strftime('%d %b %Y')
        })
    
    return render_template('farmer_support.html', crops=crops, listings=data)

@app.route('/add_listing', methods=['POST'])
@farmer_required
def add_listing():
    user = User.query.get(session['user_id'])
    
    image_path = ''
    quality_score = random.uniform(70, 95)
    
    if 'crop_image' in request.files:
        file = request.files['crop_image']
        if file and file.filename:
            filename = secure_filename(f"{datetime.now().timestamp()}_{file.filename}")
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_path = f"uploads/{filename}"
    
    expiry_date = datetime.now() + timedelta(days=7)
    
    listing = CropListing(
        farmer_id=session['user_id'], crop_id=request.form['crop_id'],
        variety_id=request.form['variety_id'], quantity=float(request.form['quantity']),
        quantity_unit=request.form['quantity_unit'], price=float(request.form['price']),
        description=request.form.get('description', ''), image_path=image_path,
        quality_score=quality_score, contact_no=user.mobile,
        address=f"{user.village}, {user.district}, {user.state}",
        latitude=user.latitude, longitude=user.longitude, expiry_date=expiry_date
    )
    
    db.session.add(listing)
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/mandi_recommendation')
@login_required
def mandi_recommendation():
    crops = Crop.query.all()
    user = User.query.get(session['user_id'])
    all_mandis = Mandi.query.all()
    
    # Calculate distances for all mandis
    mandis_with_distance = []
    if user.latitude and user.longitude:
        for mandi in all_mandis:
            if mandi.latitude and mandi.longitude:
                distance = haversine_distance(user.latitude, user.longitude, mandi.latitude, mandi.longitude)
                mandis_with_distance.append({'mandi': mandi, 'distance': round(distance, 1) if distance else 999})
        mandis_with_distance.sort(key=lambda x: x['distance'])
    else:
        for mandi in all_mandis:
            mandis_with_distance.append({'mandi': mandi, 'distance': None})
    
    return render_template('mandi_recommendation.html', crops=crops, user=user, mandis=mandis_with_distance)

@app.route('/calculate_mandi_profits')
@login_required
def calculate_mandi_profits():
    crop_id = request.args.get('crop_id', type=int)
    variety_id = request.args.get('variety_id', type=int)
    quantity = request.args.get('quantity', type=float, default=100)
    
    if not crop_id or not variety_id:
        return jsonify({'error': 'Please select crop and variety'})
    
    user = User.query.get(session['user_id'])
    
    if not user.latitude or not user.longitude:
        return jsonify({'error': 'Please enable location access'})
    
    nearby_mandis = find_nearby_mandis(user.latitude, user.longitude, radius_km=100)
    
    if not nearby_mandis:
        return jsonify({'error': 'No mandis found nearby'})
    
    profits = []
    for item in nearby_mandis[:10]:
        profit_data = calculate_mandi_profit(
            item['mandi'], crop_id, variety_id, quantity,
            user.latitude, user.longitude
        )
        if profit_data:
            profit_data['distance'] = item['distance']
            profits.append(profit_data)
    
    profits.sort(key=lambda x: x['net_profit'], reverse=True)
    
    return jsonify({
        'mandis': profits[:5],
        'user_location': {'lat': user.latitude, 'lon': user.longitude}
    })

@app.route('/voice_assistant', methods=['POST'])
def voice_assistant():
    query = request.json.get('query', '').lower()
    language = session.get('language', 'mr')
    
    responses = {
        'onion': {
            'mr': 'कांद्याचा आजचा भाव १२०० रुपये प्रति क्विंटल आहे',
            'hi': 'प्याज का आज का भाव १२०० रुपये प्रति क्विंटल है',
            'en': 'Today onion price is 1200 rupees per quintal'
        },
        'tomato': {
            'mr': 'टोमॅटोचा आजचा भाव ८०० रुपये प्रति क्विंटल आहे',
            'hi': 'टमाटर का आज का भाव ८०० रुपये प्रति क्विंटल है',
            'en': 'Today tomato price is 800 rupees per quintal'
        },
        'potato': {
            'mr': 'बटाट्याचा आजचा भाव ६०० रुपये प्रति क्विंटल आहे',
            'hi': 'आलू का आज का भाव ६०० रुपये प्रति क्विंटल है',
            'en': 'Today potato price is 600 rupees per quintal'
        },
        'weather': {
            'mr': 'उद्या हवामान स्वच्छ असेल',
            'hi': 'कल मौसम साफ रहेगा',
            'en': 'Tomorrow weather will be clear'
        },
        'mandi': {
            'mr': 'तुमच्या जवळची मंडी पुणे मंडी आहे',
            'hi': 'आपके पास की मंडी पुणे मंडी है',
            'en': 'Your nearest mandi is Pune mandi'
        },
        'help': {
            'mr': 'मी तुम्हाला बाजारभाव, हवामान, जवळची मंडी याबद्दल माहिती देऊ शकतो',
            'hi': 'मैं आपको बाजार भाव, मौसम, पास की मंडी के बारे में जानकारी दे सकता हूं',
            'en': 'I can help you with market prices, weather, nearby mandis'
        }
    }
    
    response = responses['help'][language]
    for key in responses:
        if key in query:
            response = responses[key].get(language, responses[key]['en'])
            break
    
    return jsonify({'response': response, 'language': language})

@app.route('/set_language/<lang>')
def set_language(lang):
    if lang in ['mr', 'hi', 'en']:
        session['language'] = lang
        if 'user_id' in session:
            user = User.query.get(session['user_id'])
            if user:
                user.language = lang
                db.session.commit()
    return redirect(request.referrer or url_for('index'))

@app.route('/dealer_dashboard')
@dealer_required
def dealer_dashboard():
    crops = Crop.query.all()
    listings = CropListing.query.filter_by(status='available').order_by(CropListing.created_at.desc()).all()
    
    data = []
    user = User.query.get(session['user_id'])
    
    for listing in listings:
        farmer = User.query.get(listing.farmer_id)
        crop = Crop.query.get(listing.crop_id)
        variety = Variety.query.get(listing.variety_id)
        
        lang = session.get('language', 'mr')
        if lang == 'mr':
            crop_name = crop.name_mr
            variety_name = variety.name_mr if variety else ''
        elif lang == 'hi':
            crop_name = crop.name_hi
            variety_name = variety.name_hi if variety else ''
        else:
            crop_name = crop.name
            variety_name = variety.name if variety else ''
        
        distance = None
        if (user.latitude and user.longitude and 
            listing.latitude and listing.longitude):
            distance = haversine_distance(
                user.latitude, user.longitude,
                listing.latitude, listing.longitude
            )
        
        data.append({
            'id': listing.id, 'farmer_name': farmer.name, 'contact': farmer.mobile,
            'crop': crop_name, 'crop_id': crop.id, 'variety': variety_name,
            'variety_id': variety.id if variety else None, 'quantity': listing.quantity,
            'unit': listing.quantity_unit, 'price': listing.price,
            'quality': listing.quality_score, 'image': listing.image_path,
            'address': listing.address, 'description': listing.description,
            'distance': round(distance, 1) if distance else None,
            'latitude': listing.latitude, 'longitude': listing.longitude,
            'created_at': listing.created_at.strftime('%d %b %Y')
        })
    
    return render_template('dealer_dashboard.html', crops=crops, listings=data)

@app.route('/get_farmer_details/<int:listing_id>')
@login_required
def get_farmer_details(listing_id):
    listing = CropListing.query.get(listing_id)
    
    if not listing:
        return jsonify({'success': False})
    
    farmer = User.query.get(listing.farmer_id)
    crop = Crop.query.get(listing.crop_id)
    variety = Variety.query.get(listing.variety_id)
    
    lang = session.get('language', 'mr')
    
    if lang == 'mr':
        crop_name = crop.name_mr
        variety_name = variety.name_mr if variety else ''
    elif lang == 'hi':
        crop_name = crop.name_hi
        variety_name = variety.name_hi if variety else ''
    else:
        crop_name = crop.name
        variety_name = variety.name if variety else ''
    
    return jsonify({
        'success': True,
        'farmer': {
            'name': farmer.name, 'mobile': farmer.mobile,
            'village': farmer.village, 'district': farmer.district, 'state': farmer.state
        },
        'listing': {
            'crop': crop_name, 'variety': variety_name,
            'quantity': listing.quantity, 'unit': listing.quantity_unit,
            'price': listing.price, 'address': listing.address,
            'latitude': listing.latitude, 'longitude': listing.longitude
        }
    })

@app.route('/profile')
@login_required
def profile():
    user = User.query.get(session['user_id'])
    
    if user.user_type == 'farmer':
        listings = CropListing.query.filter_by(farmer_id=user.id).count()
        total_sold = CropListing.query.filter_by(farmer_id=user.id, status='sold').count()
    else:
        listings = None
        total_sold = None
    
    return render_template('profile.html', user=user, listings=listings, total_sold=total_sold)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ==================== DATABASE INITIALIZATION ====================

def init_database():
    if Crop.query.count() == 0:
        crops = [
            Crop(name='Onion', name_mr='कांदा', name_hi='प्याज', category='Vegetable', 
                 min_price=800, max_price=2500, season='Rabi', icon='fa-solid fa-circle'),
            Crop(name='Tomato', name_mr='टोमॅटो', name_hi='टमाटर', category='Vegetable', 
                 min_price=500, max_price=3000, season='Summer', icon='fa-solid fa-circle'),
            Crop(name='Potato', name_mr='बटाटा', name_hi='आलू', category='Vegetable', 
                 min_price=600, max_price=2000, season='Rabi', icon='fa-solid fa-circle'),
            Crop(name='Wheat', name_mr='गहू', name_hi='गेहूं', category='Grain', 
                 min_price=1800, max_price=2500, season='Rabi', icon='fa-solid fa-wheat'),
            Crop(name='Rice', name_mr='तांदूळ', name_hi='चावल', category='Grain', 
                 min_price=1500, max_price=4000, season='Kharif', icon='fa-solid fa-bowl-rice'),
        ]
        for crop in crops:
            db.session.add(crop)
        db.session.commit()
        
        varieties_data = {
            1: [
                {'name': 'Red Onion', 'name_mr': 'लाल कांदा', 'name_hi': 'लाल प्याज', 'quality': 85, 'days': 120},
                {'name': 'White Onion', 'name_mr': 'सफेद कांदा', 'name_hi': 'सफेद प्याज', 'quality': 80, 'days': 115},
            ],
            2: [
                {'name': 'Desi Tomato', 'name_mr': 'देसी टोमॅटो', 'name_hi': 'देसी टमाटर', 'quality': 82, 'days': 90},
                {'name': 'Hybrid Tomato', 'name_mr': 'संकरित टोमॅटो', 'name_hi': 'हाइब्रिड टमाटर', 'quality': 88, 'days': 85},
            ],
            3: [
                {'name': 'Desi Potato', 'name_mr': 'देसी बटाटा', 'name_hi': 'देसी आलू', 'quality': 80, 'days': 100},
                {'name': 'Hybrid Potato', 'name_mr': 'संकरित बटाटा', 'name_hi': 'हाइब्रिड आलू', 'quality': 85, 'days': 95},
            ],
        }
        
        for crop_id, varieties in varieties_data.items():
            for var in varieties:
                variety = Variety(
                    crop_id=crop_id, name=var['name'], name_mr=var['name_mr'], name_hi=var['name_hi'],
                    quality_score=var['quality'], maturity_days=var['days'], season='All'
                )
                db.session.add(variety)
        
        mandis = [
            Mandi(name='Pune Mandi', name_mr='पुणे मंडी', name_hi='पुणे मंडी',
                  state='Maharashtra', district='Pune', latitude=18.5204, longitude=73.8567,
                  address='Gultekdi, Pune', phone='020-24450000', opening_time='6:00 AM - 2:00 PM',
                  facilities=json.dumps(['Parking', 'Weighbridge']), transport_cost_per_km=50),
            Mandi(name='Satara Mandi', name_mr='सातारा मंडी', name_hi='सातारा मंडी',
                  state='Maharashtra', district='Satara', latitude=17.6805, longitude=74.0183,
                  address='Power House Road, Satara', phone='02162-234567',
                  opening_time='7:00 AM - 3:00 PM', facilities=json.dumps(['Parking']), transport_cost_per_km=45),
            Mandi(name='Sangli Mandi', name_mr='सांगली मंडी', name_hi='सांगली मंडी',
                  state='Maharashtra', district='Sangli', latitude=16.8500, longitude=74.5833,
                  address='Vishrambag, Sangli', phone='0233-223456',
                  opening_time='6:30 AM - 2:30 PM', facilities=json.dumps(['Parking', 'Cold Storage']), transport_cost_per_km=40),
            Mandi(name='Kolhapur Mandi', name_mr='कोल्हापूर मंडी', name_hi='कोल्हापूर मंडी',
                  state='Maharashtra', district='Kolhapur', latitude=16.7050, longitude=74.2433,
                  address='Shivaji University Road, Kolhapur', phone='0231-265678',
                  opening_time='7:00 AM - 3:00 PM', facilities=json.dumps(['Parking', 'Weighbridge', 'Cold Storage']), transport_cost_per_km=55),
            Mandi(name='Nashik Mandi', name_mr='नाशिक मंडी', name_hi='नाशिक मंडी',
                  state='Maharashtra', district='Nashik', latitude=19.9975, longitude=73.7898,
                  address='Agricultural Produce Market, Nashik', phone='0253-234567',
                  opening_time='5:30 AM - 1:30 PM', facilities=json.dumps(['Parking', 'Weighbridge']), transport_cost_per_km=48),
            Mandi(name='Bangalore Mandi', name_mr='बंगलोर मंडी', name_hi='बैंगलोर मंडी',
                  state='Karnataka', district='Bangalore', latitude=12.9716, longitude=77.5946,
                  address='KR Market, Bangalore', phone='080-22223333',
                  opening_time='6:00 AM - 2:00 PM', facilities=json.dumps(['Parking', 'Cold Storage', 'Weighbridge']), transport_cost_per_km=60),
        ]
        for mandi in mandis:
            db.session.add(mandi)
        
        db.session.commit()

with app.app_context():
    db.create_all()
    init_database()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)