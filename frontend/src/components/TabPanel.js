import React from 'react';

function TabPanel({ openFiles, activeFile, onTabSelect, onTabClose }) {
  if (openFiles.length === 0) {
    return null; // Eğer açık dosya yoksa hiçbir şey gösterme
  }

  return (
    <div className="tab-panel">
      {openFiles.map(file => (
        <div 
          key={file} 
          className={`tab-item ${file === activeFile ? 'active' : ''}`}
          onClick={() => onTabSelect(file)}
        >
          <span className="tab-filename">{file}</span>
          <button 
            className="tab-close-button" 
            title="Sekmeyi Kapat"
            onClick={(e) => {
              e.stopPropagation(); // Üstteki onClick'in tetiklenmesini engelle
              onTabClose(file);
            }}
          >
            &times;
          </button>
        </div>
      ))}
    </div>
  );
}

export default TabPanel;