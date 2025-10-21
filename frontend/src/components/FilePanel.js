import React, { useState, useRef, useEffect } from 'react';
import { FiUpload, FiFilePlus, FiX } from 'react-icons/fi';

function FilePanel({ files, activeFile, onUpload, onDelete, onCreate, onFileSelect, isVisible, toggleVisibility }) {
  const fileInputRef = useRef(null);
  const listRef = useRef(null);

  // --- HANDLER FONKSİYONLARI ---

  // Dosya Yükle butonuna tıklandığında
  const handleUploadClick = () => {
    fileInputRef.current.click();
  };
  
  // Yeni Dosya Oluştur butonuna tıklandığında
  const handleCreateClick = () => {
    const filename = window.prompt(
      "Yeni dosyanın adını girin (örn: utils.py):\n\n" +
      "İzin verilen tipler: .py, .txt, .png, .jpg, .jpeg, .gif, .bmp, .svg, " +
      ".doc, .docx, .xls, .xlsx, .ppt, .pptx, .pdf"
    );
    // Kullanıcı bir isim girerse ve bu isim boşluktan ibaret değilse
    if (filename && filename.trim()) {
      onCreate(filename.trim());
    }
  };

  // Kullanıcı bilgisayarından bir dosya seçtiğinde
  const handleFileChange = (event) => {
    const file = event.target.files[0];
    if (file) {
      const reader = new FileReader();
      // Dosya okuma tamamlandığında onUpload fonksiyonunu çağır
      reader.onload = (e) => onUpload(file.name, e.target.result);
      reader.readAsArrayBuffer(file);
    }
    // Aynı dosyayı tekrar seçebilmek için input'un değerini sıfırla
    event.target.value = null; 
  };

  // --- FİLTRELEME ---

  // Backend'in kullandığı .last_active dosyalarını arayüzde gösterme
  const filteredFiles = files.filter(file => !file.endsWith('.last_active'));

  // Aktif dosyayı görünür alana getir
  useEffect(() => {
    if (!listRef.current) return;
    const activeEl = listRef.current.querySelector('.file-item.active');
    if (activeEl && typeof activeEl.scrollIntoView === 'function') {
      activeEl.scrollIntoView({ block: 'nearest' });
    }
  }, [activeFile, files]);

  // --- RENDER ---

  return (
    // Görünürlük durumuna göre ana div'e class ekle
    <div className={`file-panel ${isVisible ? 'visible' : 'hidden'}`}>
      {/* Panel Başlığı ve Gizle/Göster Butonu */}
      <div className="panel-header">
        <div>
          <h3>Proje Dosyaları</h3>
          <p className="panel-subtitle">Dosyalarınızı buradan yönetin</p>
        </div>
        <button
          type="button"
          onClick={toggleVisibility}
          className="icon-button ghost"
          title={isVisible ? "Paneli Gizle" : "Paneli Göster"}
        >
          <FiX />
        </button>
      </div>

      {/* Dosya Listesi */}
      <div className="file-list" ref={listRef}>
        {filteredFiles.length === 0 && <p className="empty-message">Henüz dosya yok.</p>}
        {filteredFiles.map((file) => (
          <div 
            key={file} 
            className={`file-item ${file === activeFile ? 'active' : ''}`}
            onClick={() => onFileSelect(file)}
          >
            <span className="file-name" title={file}>{file}</span>
            <button 
              onClick={(e) => { 
                e.stopPropagation(); // Silme butonuna basınca dosyanın seçilmesini engelle
                onDelete(file); 
              }} 
              className="icon-button danger" 
              title="Dosyayı Sil"
            >
              <FiX />
            </button>
          </div>
        ))}
      </div>

      {/* Gizli Dosya Yükleme Input'u */}
      <input
        type="file"
        ref={fileInputRef}
        style={{ display: 'none' }}
        accept=".py,.txt,.png,.jpg,.jpeg,.gif,.bmp,.svg,.ico,.webp,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.pdf"
        onChange={handleFileChange}
      />

      {/* Aksiyon Butonları */}
      <div className="file-actions">
        <button onClick={handleUploadClick} className="button ghost">
          <FiUpload />
          <span>Dosya Yükle</span>
        </button>
        <button onClick={handleCreateClick} className="button primary">
          <FiFilePlus />
          <span>Dosya Oluştur</span>
        </button>
      </div>
    </div>
  );
}

export default FilePanel;