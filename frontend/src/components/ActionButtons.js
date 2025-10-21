import React from 'react';
import { FiPlay, FiSquare } from 'react-icons/fi';

function ActionButtons({ onRun, onStop, isConnected, isRunning }) {
  return (
    <div className="main-actions">
      <button onClick={onRun} className="button primary" disabled={!isConnected}>
        <FiPlay />
        <span>{isConnected ? 'ÇALIŞTIR' : 'BAĞLANIYOR...'}</span>
      </button>
      <button onClick={onStop} className="button ghost" disabled={!isConnected || !isRunning} title="Çalışmayı Durdur">
        <FiSquare />
        <span>DURDUR</span>
      </button>
    </div>
  );
}

export default ActionButtons;