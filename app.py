from flask import Flask, jsonify, request, render_template, url_for, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
import os
import hashlib
from time import time
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
import shutil
import pickle

# Import blockchain class
from blockchain import Blockchain

# --- Configuration ---
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///certificates1.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
db = SQLAlchemy(app)

# Initialize persistent blockchain
blockchain = Blockchain()

# --- Database Model ---
class Certificate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    recipient_name = db.Column(db.String(100), nullable=False)
    course_name = db.Column(db.String(100), nullable=False)
    issue_date = db.Column(db.String(50), nullable=False)
    final_file_path = db.Column(db.String(255), nullable=False)  # only filename
    certificate_content_hash = db.Column(db.String(64), nullable=False)
    certichain_id = db.Column(db.String(64), unique=True, nullable=False)

    def __repr__(self):
        return f'<Cert {self.certichain_id[:10]} - {self.recipient_name}>'

# --- Utility Functions ---
def hash_file(filepath):
    hasher = hashlib.sha256()
    try:
        with open(filepath, 'rb') as file:
            while chunk := file.read(4096):
                hasher.update(chunk)
        return hasher.hexdigest()
    except FileNotFoundError:
        return None

def mock_ocr_extract():
    return {
        'name': request.form.get('recipient_name', 'DEFAULT_NAME_ERROR'),
        'course': request.form.get('course_name', 'DEFAULT_COURSE_ERROR'),
        'date': datetime.now().strftime("%Y-%m-%d")
    }

def stamp_certificate(input_path, output_path, certichain_id):
    try:
        if not input_path.lower().endswith(('.png', '.jpg', '.jpeg')):
            shutil.copyfile(input_path, output_path)
            return True

        img = Image.open(input_path).convert("RGB")
        draw = ImageDraw.Draw(img)
        width, height = img.size
        truncated_id = certichain_id[:6]
        text = f"CertiChain ID: {truncated_id}"
        font_size = max(20, int(height / 50))

        try:
            font = ImageFont.truetype("arial.ttf", font_size)
        except IOError:
            font = ImageFont.load_default()

        text_bbox = draw.textbbox((0, 0), text, font=font)
        text_w = text_bbox[2] - text_bbox[0]
        text_h = text_bbox[3] - text_bbox[1]
        position = (width - text_w - 20, height - text_h - 20)

        draw.text(position, text, fill=(255, 0, 0), font=font)
        img.save(output_path)
        return True

    except Exception as e:
        print(f"CRITICAL STAMPING ERROR: {e}")
        return False

def convert_image_to_format(stamped_image_path, target_format):
    base_name = os.path.splitext(os.path.basename(stamped_image_path))[0]
    final_filename = f"{base_name}_final.{target_format.lower()}"
    final_filepath = os.path.join(app.config['UPLOAD_FOLDER'], final_filename)

    try:
        img = Image.open(stamped_image_path).convert("RGB")
        if target_format.lower() == 'pdf':
            img.save(final_filepath, save_all=True, format='PDF')
        elif target_format.lower() == 'jpg':
            img.save(final_filepath, format='JPEG')
        else:
            img.save(final_filepath, format='PNG')
        return final_filepath, final_filename
    except Exception as e:
        print(f"CRITICAL CONVERSION ERROR: {e}")
        return stamped_image_path, os.path.basename(stamped_image_path)

# --- Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/issue_certificate', methods=['GET', 'POST'])
def issue_certificate():
    if request.method == 'POST':
        download_format = request.form.get('download_format', 'png').lower()
        file = request.files.get('certificate_template')

        if not file or file.filename == '':
            return jsonify({'message': 'No certificate file uploaded.'}), 400
        if not file.filename.lower().endswith(('.png', '.jpg', '.jpeg')):
            return jsonify({'message': 'Upload only PNG/JPG images.'}), 400

        filename = secure_filename(file.filename)
        original_filename = f"original_{int(time())}_{filename}"
        original_path = os.path.join(app.config['UPLOAD_FOLDER'], original_filename)
        file.save(original_path)

        certificate_content_hash = hash_file(original_path)
        if not certificate_content_hash:
            return jsonify({'message': 'Failed to calculate file hash.'}), 500

        data = mock_ocr_extract()
        recipient_name = data['name']
        course_name = data['course']
        issue_date = data['date']
        issuer_id = "CertiChain_Admin_001"

        blockchain.new_certificate(certificate_content_hash, recipient_name, issuer_id)
        last_block = blockchain.last_block
        proof = blockchain.proof_of_work(last_block['proof'])
        mined_block = blockchain.new_block(proof, blockchain.hash(last_block))
        certichain_id = blockchain.hash(mined_block)

        stamped_temp_path = os.path.join(app.config['UPLOAD_FOLDER'], f"stamped_{certichain_id}.png")
        if not stamp_certificate(original_path, stamped_temp_path, certichain_id):
            os.remove(original_path)
            if os.path.exists(stamped_temp_path):
                os.remove(stamped_temp_path)
            return jsonify({'message': 'Critical failure during stamping.'}), 500

        final_file_path, final_filename = convert_image_to_format(stamped_temp_path, download_format)

        # Cleanup temp + original
        for p in [original_path, stamped_temp_path]:
            if os.path.exists(p):
                os.remove(p)

        try:
            cert = Certificate(
                recipient_name=recipient_name,
                course_name=course_name,
                issue_date=issue_date,
                final_file_path=final_filename,
                certificate_content_hash=certificate_content_hash,
                certichain_id=certichain_id,
            )
            db.session.add(cert)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            if os.path.exists(final_file_path): os.remove(final_file_path)
            return jsonify({'message': f'Database Error: {str(e)}'}), 500

        download_url = url_for('uploaded_file', filename=final_filename)
        return jsonify({
            "message": f"Certificate issued successfully ({download_format.upper()})!",
            "CertiChain_ID": certichain_id,
            "display_id": certichain_id[:6],
            "download_link": download_url
        }), 200

    return render_template('issue_form.html')

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)

@app.route('/preview/<filename>')
def file_preview(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=False)

@app.route('/verify', methods=['GET'])
def verify_form():
    return render_template('verify.html', certichain_id=request.args.get('id', ''))

@app.route('/admin_list')
def admin_list():
    all_certs = Certificate.query.all()
    return render_template('admin_list.html', certificates=all_certs)

@app.route('/view_certificate/<certichain_id>')
def view_certificate(certichain_id):
    cert = Certificate.query.filter_by(certichain_id=certichain_id).first()
    if not cert and len(certichain_id) <= 8:
        cert = Certificate.query.filter(Certificate.certichain_id.startswith(certichain_id)).first()
    if not cert:
        return render_template('verification_result.html', status='FAIL', message='Certificate not found.', details={})

    # ✅ FIX: use final file path (no more stamped_temp)
    file_basename = cert.final_file_path
    download_url = url_for('uploaded_file', filename=file_basename)
    preview_url = url_for('file_preview', filename=file_basename)

    # blockchain verification
    original_chain_hash = None
    for block in blockchain.chain:
        if "certificates" in block:
            for c in block["certificates"]:
                if c["hash"] == cert.certificate_content_hash:
                    original_chain_hash = c["hash"]
                    break
            if original_chain_hash:
                break

    if cert.certificate_content_hash == original_chain_hash:
        return render_template('view_certificate.html',
                               cert=cert,
                               download_url=download_url,
                               preview_url=preview_url)
    else:
        details = {
            "Blockchain_Original_Hash": original_chain_hash or "Not Found",
            "DB_Recorded_Original_Hash": cert.certificate_content_hash,
            "Note": "Certificate tampered or link broken."
        }
        return render_template('verification_result.html',
                               status='TAMPERED',
                               message='Integrity compromised.',
                               details=details)

@app.route('/check_verification', methods=['POST'])
def check_verification():
    cert_id = request.form['certichain_id'].lower()
    if len(cert_id) <= 8:
        cert = Certificate.query.filter(Certificate.certichain_id.startswith(cert_id)).first()
    else:
        cert = Certificate.query.filter_by(certichain_id=cert_id).first()
    if not cert:
        return jsonify({"status": "FAIL", "message": "Certificate not found."}), 404

    return jsonify({
        "status": "SUCCESS",
        "message": "Certificate found.",
        "redirect_url": url_for('view_certificate', certichain_id=cert.certichain_id)
    }), 200

@app.route('/full_chain')
def full_chain():
    return jsonify({"chain": blockchain.chain, "length": len(blockchain.chain)}), 200

# --- Initialization ---
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(host="0.0.0.0", port=5000, debug=True)
