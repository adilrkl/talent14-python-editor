import React from 'react';

function OutputPanel({ runMode, terminalOutput, vncScreenRef, terminalEndRef, stdinValue, onStdinChange, onSendStdin, isConnected }) {
  return (
    <div className="output-panel">
      {runMode === 'gui' && (
        <div className="vnc-wrapper">
          <div className="panel-heading">
            <span className="heading-dot" />
            <span className="heading-title">Uygulama Çıktısı</span>
          </div>
          <div className="vnc-screen" ref={vncScreenRef} />
        </div>
      )}
      <div className="terminal-wrapper">
        <div className="panel-heading">
          <span className="heading-dot" />
          <span className="heading-title">Terminal</span>
        </div>
        <div className="terminal">
          <pre>{terminalOutput}</pre>
          <div ref={terminalEndRef} />
        </div>
        <div className="stdin-bar">
          <input
            type="text"
            className="stdin-input"
            placeholder="Girdi yazın ve Enter'a basın"
            value={stdinValue}
            onChange={(e) => onStdinChange?.(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && stdinValue?.length >= 0) {
                onSendStdin?.(true);
              }
            }}
            disabled={!isConnected}
            aria-label="Standart girdi"
          />
          <button
            type="button"
            className="primary"
            onClick={() => onSendStdin?.(true)}
            disabled={!isConnected}
            aria-label="Girdiyi gönder"
          >
            Gönder
          </button>
        </div>
      </div>
    </div>
  );
}

export default OutputPanel;