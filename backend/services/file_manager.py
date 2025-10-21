# backend/services/file_manager.py
import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from sqlalchemy.orm import Session
from werkzeug.utils import secure_filename

from config import AppConfig
from models import UserFile
from database import SessionLocal

class FileManager:
    """
    Kullanıcı dosyalarıyla ilgili tüm S3 ve veritabanı operasyonlarından
    sorumlu uzman sınıf.
    """
    # Text dosya uzantıları
    TEXT_EXTENSIONS = {'.py', '.txt', '.md', '.json', '.yaml', '.yml', '.csv', '.xml', '.html', '.css', '.js', '.jsx', '.ts', '.tsx', '.sh', '.bat', '.ini', '.cfg', '.conf'}
    
    # İzin verilen dosya uzantıları
    ALLOWED_EXTENSIONS = {
        # Python ve text dosyaları
        '.py', '.txt',
        # Resim dosyaları
        '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.svg', '.ico', '.webp',
        # Microsoft Office dosyaları
        '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
        # PDF
        '.pdf'
    }
    
    def __init__(self, socketio):
        self.socketio = socketio
        # Boto3 S3 client'ını oluştur. Lokal MinIO için endpoint_url gerekli.
        client_kwargs = {
            'service_name': 's3',
            'endpoint_url': AppConfig.S3_ENDPOINT_URL,
            'aws_access_key_id': AppConfig.S3_ACCESS_KEY_ID,
            'aws_secret_access_key': AppConfig.S3_SECRET_ACCESS_KEY,
        }
        if AppConfig.S3_REGION_NAME:
            client_kwargs['region_name'] = AppConfig.S3_REGION_NAME
        # Signature version
        client_kwargs['config'] = Config(signature_version=AppConfig.S3_SIGNATURE_VERSION)
        
        self.s3_client = boto3.client(**client_kwargs)
        self.bucket_name = AppConfig.S3_BUCKET_NAME
        print(f"[FileManager] Initialized for S3 operations (Endpoint: {AppConfig.S3_ENDPOINT_URL}).")

    def _log(self, sid, context, message):
        from datetime import datetime
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        print(f"{timestamp} | [{sid or 'NO_SID'}][{context}] {message}", flush=True)

    def _get_db(self) -> Session:
        return SessionLocal()

    def _generate_s3_key(self, user_token, filename):
        """S3 için benzersiz bir dosya yolu (key) oluşturur."""
        return f"{secure_filename(user_token)}/{secure_filename(filename)}"
    
    def _is_text_file(self, filename):
        """Dosyanın text dosyası olup olmadığını kontrol eder."""
        import os
        ext = os.path.splitext(filename)[1].lower()
        return ext in self.TEXT_EXTENSIONS
    
    def _is_allowed_file(self, filename):
        """Dosyanın izin verilen tipte olup olmadığını kontrol eder."""
        import os
        ext = os.path.splitext(filename)[1].lower()
        return ext in self.ALLOWED_EXTENSIONS

    def initialize_user_space(self, user_token):
        """Yeni kullanıcı için varsayılan dosyayı S3 ve DB'de oluşturur."""
        db = self._get_db()
        try:
            if not db.query(UserFile).filter_by(user_token=user_token).first():
                self._log(None, "init_space", f"Creating default 'main.py' for user {user_token} in S3 and DB.")
                s3_key = self._generate_s3_key(user_token, "main.py")
                
                # 1. Varsayılan kodu S3'e yükle
                self.s3_client.put_object(
                    Bucket=self.bucket_name,
                    Key=s3_key,
                    Body=AppConfig.DEFAULT_PYTHON_CODE.encode('utf-8')
                )
                
                # 2. Metadata'yı DB'ye kaydet
                default_file = UserFile(user_token=user_token, filename="main.py", s3_key=s3_key)
                db.add(default_file)
                db.commit()
        finally:
            db.close()

    def emit_file_list(self, sid, user_token):
        """Bir kullanıcının dosya listesini veritabanından alır ve client'a emit eder."""
        db = self._get_db()
        try:
            files = db.query(UserFile.filename).filter_by(user_token=user_token).all()
            file_list = [f[0] for f in files]
            self.socketio.emit('file_list', {'files': file_list}, room=sid)
        except Exception as e:
            self._log(sid, "emit_files", f"Error listing files from DB: {e}")
        finally:
            db.close()

    def handle_get_content(self, session, data):
        sid = session.sid
        db = self._get_db()
        try:
            filename = secure_filename(data.get('filename', ''))
            if not filename: return

            user_file = db.query(UserFile).filter_by(user_token=session.token, filename=filename).first()
            if user_file:
                s3_object = self.s3_client.get_object(Bucket=self.bucket_name, Key=user_file.s3_key)
                content_bytes = s3_object['Body'].read()
                # Sadece text dosyaları decode et
                if self._is_text_file(filename):
                    content = content_bytes.decode('utf-8')
                    self.socketio.emit('file_content', {'filename': filename, 'content': content}, room=sid)
                else:
                    # Binary dosyalar için warning
                    self._log(sid, "read_file_s3", f"Cannot display binary file: {filename}")
        except ClientError as e:
            self._log(sid, "read_file_s3", f"S3 ERROR for {filename}: {e}")
        finally:
            db.close()

    def handle_save_content(self, session, data):
        sid = session.sid
        db = self._get_db()
        try:
            filename = secure_filename(data.get('filename', ''))
            content = data.get('content', '')
            if not filename: return
            
            s3_key = self._generate_s3_key(session.token, filename)
            self.s3_client.put_object(Bucket=self.bucket_name, Key=s3_key, Body=content.encode('utf-8'))
            
            if not db.query(UserFile).filter_by(s3_key=s3_key).first():
                new_file = UserFile(user_token=session.token, filename=filename, s3_key=s3_key)
                db.add(new_file)
                db.commit()
                self.emit_file_list(sid, session.token)
                
            self.socketio.emit('save_success', {'filename': filename}, room=sid)
        except Exception as e:
            self._log(sid, "save_file_s3", f"ERROR: {e}")
        finally:
            db.close()

    def handle_create_file(self, session, data):
        sid = session.sid
        db = self._get_db()
        try:
            filename = secure_filename(data.get('filename', ''))
            if not filename: 
                return
            
            # Dosya tipi kontrolü
            if not self._is_allowed_file(filename):
                self._log(sid, "create_file_s3", f"File type not allowed: {filename}")
                self.socketio.emit('error', {
                    'data': f"'{filename}' dosya tipi desteklenmiyor. İzin verilen tipler: Python (.py), Text (.txt), Resim (.png, .jpg, vb.), Office (.docx, .xlsx, .pptx)"
                }, room=sid)
                return
            
            s3_key = self._generate_s3_key(session.token, filename)
            
            if not db.query(UserFile).filter_by(s3_key=s3_key).first():
                # 1. S3'e boş bir dosya yükle
                self.s3_client.put_object(Bucket=self.bucket_name, Key=s3_key, Body=b'')
                # 2. DB'ye metadata ekle
                new_file = UserFile(user_token=session.token, filename=filename, s3_key=s3_key)
                db.add(new_file)
                db.commit()
                self.emit_file_list(sid, session.token)
        except Exception as e:
            self._log(sid, "create_file_s3", f"ERROR: {e}")
        finally:
            db.close()
            
    def handle_delete_file(self, session, data):
        sid = session.sid
        db = self._get_db()
        try:
            filename = secure_filename(data.get('filename', ''))
            if not filename: return

            file_to_delete = db.query(UserFile).filter_by(user_token=session.token, filename=filename).first()
            if file_to_delete:
                self.s3_client.delete_object(Bucket=self.bucket_name, Key=file_to_delete.s3_key)
                db.delete(file_to_delete)
                db.commit()
                self.emit_file_list(sid, session.token)
        except Exception as e:
            self._log(sid, "delete_file_s3", f"ERROR: {e}")
        finally:
            db.close()

    def handle_upload_file(self, session, data):
        sid = session.sid
        db = self._get_db()
        try:
            filename = secure_filename(data.get('filename', ''))
            file_data_bytes = data.get('filedata')
            if not filename or not file_data_bytes: 
                return
            
            # Dosya tipi kontrolü
            if not self._is_allowed_file(filename):
                self._log(sid, "upload_file_s3", f"File type not allowed: {filename}")
                self.socketio.emit('error', {
                    'data': f"'{filename}' dosya tipi desteklenmiyor. İzin verilen tipler: Python (.py), Text (.txt), Resim (.png, .jpg, vb.), Office (.docx, .xlsx, .pptx)"
                }, room=sid)
                return

            s3_key = self._generate_s3_key(session.token, filename)
            self.s3_client.put_object(Bucket=self.bucket_name, Key=s3_key, Body=file_data_bytes)

            if not db.query(UserFile).filter_by(s3_key=s3_key).first():
                new_file = UserFile(user_token=session.token, filename=filename, s3_key=s3_key)
                db.add(new_file)
                db.commit()

            self.emit_file_list(sid, session.token)
        except Exception as e:
            self._log(sid, "upload_file_s3", f"ERROR: {e}")
        finally:
            db.close()
            
    def get_all_user_files_for_exec(self, user_token: str) -> dict:
        """
        Returns dict with:
        - 'text_files': dict of filename -> content (str)
        - 'binary_files': dict of filename -> content (bytes)
        """
        db = self._get_db()
        text_files = {}
        binary_files = {}
        try:
            user_files = db.query(UserFile).filter_by(user_token=user_token).all()
            for user_file in user_files:
                try:
                    s3_object = self.s3_client.get_object(Bucket=self.bucket_name, Key=user_file.s3_key)
                    content_bytes = s3_object['Body'].read()
                    
                    # Dosya tipine göre ayır
                    if self._is_text_file(user_file.filename):
                        text_files[user_file.filename] = content_bytes.decode('utf-8')
                    else:
                        binary_files[user_file.filename] = content_bytes
                        
                except ClientError:
                    self._log(None, "get_files_s3", f"WARN: S3 object not found for key {user_file.s3_key}, skipping.")
                    continue
            return {'text_files': text_files, 'binary_files': binary_files}
        finally:
            db.close()