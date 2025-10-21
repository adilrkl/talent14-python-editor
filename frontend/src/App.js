// src/App.js (YENİ 3 SÜTUNLU YAPI - NİHAİ VERSİYON)

import React, { useState, useEffect, useRef } from 'react';
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import RFB from '@novnc/novnc/core/rfb';
import { socket } from './socket';
import { FiMenu, FiWifi, FiWifiOff, FiChevronsRight } from 'react-icons/fi';

// Bileşenleri import et
import FilePanel from './components/FilePanel';
import TabPanel from './components/TabPanel';
import EditorPanel from './components/EditorPanel';
import ActionButtons from './components/ActionButtons';

import './App.css';

function App() {
  // --- STATE YÖNETİMİ ---
  const [code, setCode] = useState('');
  const [terminalOutput, setTerminalOutput] = useState('');
  const [runMode, setRunMode] = useState('cli'); // 'cli' veya 'gui'
  const [isConnected, setIsConnected] = useState(socket.connected);
  const [files, setFiles] = useState([]);
  const [activeFile, setActiveFile] = useState('');
  const [openFiles, setOpenFiles] = useState([]);
  const [isFilePanelVisible, setIsFilePanelVisible] = useState(true);
  const [isMobileLayout, setIsMobileLayout] = useState(false);
  const [stdinValue, setStdinValue] = useState('');
  const [isRunning, setIsRunning] = useState(false);
  
  // --- REFs ---
  const rfbRef = useRef(null);
  const vncScreenRef = useRef(null);
  const terminalEndRef = useRef(null);

  // --- EFEKTLER ---

  useEffect(() => {
    terminalEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [terminalOutput]);

  useEffect(() => {
    const debounceTimer = setTimeout(() => {
      if (activeFile && code) {
        socket.emit('save_file_content', { filename: activeFile, content: code });
      }
    }, 1500);
    return () => clearTimeout(debounceTimer);
  }, [code, activeFile]);

  useEffect(() => {
    const updateLayout = () => setIsMobileLayout(window.innerWidth <= 1024);
    updateLayout();
    window.addEventListener('resize', updateLayout);
    return () => window.removeEventListener('resize', updateLayout);
  }, []);

  useEffect(() => {
    setIsFilePanelVisible(!isMobileLayout);
  }, [isMobileLayout]);

  useEffect(() => {
    const onConnect = () => {
      setIsConnected(true);
      setTerminalOutput('Backend sunucusuna başarıyla bağlanıldı.\n');
      if (!openFiles.includes('main.py')) {
        handleFileSelect('main.py');
      }
    };
    const onDisconnect = () => { setIsConnected(false); setIsRunning(false); };
    const onOutput = (data) => setTerminalOutput(prev => prev + data.data);
    const onProcessExit = (data) => { setTerminalOutput(prev => prev + `\n<CIKIS KODU>: ${data.code}\n`); setIsRunning(false); };
    const onRunMode = (data) => setRunMode(data.mode);
    const onError = (data) => setTerminalOutput(prev => prev + `\n<HATA>: ${data.data}\n`);
    const onFileList = (data) => setFiles(data.files || []);
    const onFileContent = (data) => {
      if (data && data.filename) {
        if (!openFiles.includes(data.filename)) setOpenFiles(prev => [...prev, data.filename]);
        setCode(data.content);
        setActiveFile(data.filename);
      }
    };
    const onVncReady = (data) => {
      if (rfbRef.current) rfbRef.current.disconnect();
      
      setTimeout(() => {
        if (vncScreenRef.current && data.url) {
          try {
            const newRfb = new RFB(vncScreenRef.current, data.url, { credentials: { password: '' } });
            newRfb.scaleViewport = true;
            newRfb.resizeSession = false;
            rfbRef.current = newRfb;

          } catch (e) {
            console.error("VNC bağlantı URL'si ayrıştırılamadı:", e);
            setTerminalOutput(prev => prev + `\n<HATA>: Geçersiz VNC URL'si alındı: ${data.url}\n`);
          }
        }
      }, 1000);
    };

    socket.on('connect', onConnect);
    socket.on('disconnect', onDisconnect);
    socket.on('output', onOutput);
    socket.on('process_exit', onProcessExit);
    socket.on('run_mode', onRunMode);
    socket.on('error', onError);
    socket.on('vnc_ready', onVncReady);
    socket.on('file_list', onFileList);
    socket.on('file_content', onFileContent);

    if (!socket.connected) socket.connect();

    return () => {
      // Tüm event listener'ları temizle
      Object.keys(socket._callbacks).forEach(event => socket.off(event.slice(1)));
    };
  }, [openFiles]); // Bağımlılığı sadeleştirdim

  // --- HANDLER FONKSİYONLARI ---
  const handleRunCode = () => {
    if (!socket.connected) return;
    setTerminalOutput('Kod çalıştırılıyor...\n');
    setIsRunning(true);
    if (rfbRef.current) {
      rfbRef.current.disconnect();
      rfbRef.current = null;
    }
    if (vncScreenRef.current) vncScreenRef.current.innerHTML = '';
    socket.emit('run_code', { code });
  };
  const handleStop = () => {
    if (!socket.connected) return;
    socket.emit('stop_code');
  };
  const handleSendStdin = (appendNewline = true) => {
    if (!socket.connected || stdinValue === '') return;
    socket.emit('stdin', { data: stdinValue, append_newline: appendNewline });
    setStdinValue('');
  };
  const handleUploadFile = (filename, filedata) => socket.emit('upload_file', { filename, filedata });
  const handleCreateFile = (filename) => socket.emit('create_file', { filename });
  const handleFileSelect = (filename) => {
    if (filename !== activeFile || !openFiles.includes(filename)) {
      socket.emit('get_file_content', { filename });
    }
    if (isMobileLayout) setIsFilePanelVisible(false);
  };
  const handleTabClose = (fileToClose) => {
    let newActiveFile = activeFile;
    const fileIndex = openFiles.findIndex(f => f === fileToClose);

    if (fileToClose === activeFile) {
      newActiveFile = openFiles.length > 1 ? (openFiles[fileIndex + 1] || openFiles[fileIndex - 1]) : '';
    }
    setOpenFiles(prev => prev.filter(f => f !== fileToClose));
    if (newActiveFile) handleFileSelect(newActiveFile);
    else { setActiveFile(''); setCode(''); }
  };
  const handleDeleteFile = (fileToDelete) => {
    if (window.confirm(`'${fileToDelete}' dosyasını silmek istediğinizden emin misiniz?`)) {
      if (openFiles.includes(fileToDelete)) handleTabClose(fileToDelete);
      socket.emit('delete_file', { filename: fileToDelete });
    }
  };
  const toggleFilePanelVisibility = () => setIsFilePanelVisible(prev => !prev);

  // --- RENDER FONKSİYONLARI ---
  const renderTerminal = () => (
    <div className="terminal-wrapper">
      <div className="panel-heading">
        <span className="heading-dot" />
        <span className="heading-title">TERMINAL</span>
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
            onChange={(e) => setStdinValue(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') handleSendStdin(true); }}
            disabled={!isConnected}
          />
          <button onClick={() => handleSendStdin(true)} disabled={!isConnected} className="button primary">Gönder</button>
        </div>
    </div>
  );

  const renderVncOutput = () => (
    <div className="vnc-wrapper">
      <div className="panel-heading">
        <span className="heading-dot" />
        <span className="heading-title">UYGULAMA ÇIKTISI</span>
      </div>
      <div className="vnc-screen" ref={vncScreenRef} />
    </div>
  );
  
  // --- ANA RENDER ---
  return (
    <div className="App">
      <header className="title-bar">
        <div className="title-left">
          {isMobileLayout && <button type="button" className="icon-button ghost" onClick={toggleFilePanelVisibility}><FiMenu /></button>}
          <div>
            <h1>Python Workspace</h1>
            <p className="subtitle">Modern, hızlı ve duyarlı kod editörü</p>
          </div>
        </div>
        <div className="title-right">
          <div className={`connection-status ${isConnected ? 'online' : 'offline'}`}>
            {isConnected ? <FiWifi /> : <FiWifiOff />}
            <span>{isConnected ? 'Bağlandı' : 'Bağlantı yok'}</span>
          </div>
          <ActionButtons onRun={handleRunCode} onStop={handleStop} isConnected={isConnected} isRunning={isRunning} />
        </div>
      </header>

      <div className="workspace-shell">
        {/* --- ANA YAPI 3 SÜTUNLU OLARAK GÜNCELLENDİ --- */}
        <PanelGroup direction="horizontal" className="main-container">
          
          {/* SÜTUN 1: DOSYA PANELİ (Oran: 2) */}
          {isFilePanelVisible && (
            <Panel defaultSize={20} minSize={15} order={1}>
              <FilePanel
                files={files} activeFile={activeFile} onUpload={handleUploadFile}
                onDelete={handleDeleteFile} onCreate={handleCreateFile} onFileSelect={handleFileSelect}
                isVisible={true} toggleVisibility={toggleFilePanelVisibility}
              />
            </Panel>
          )}
          {isFilePanelVisible && <PanelResizeHandle className="resize-handle" />}

          {/* SÜTUN 2: EDİTÖR (Oran: 5) */}
          <Panel defaultSize={40} minSize={30} order={2}>
            <div className="panel-card editor-card">
              <TabPanel openFiles={openFiles} activeFile={activeFile} onTabSelect={handleFileSelect} onTabClose={handleTabClose} />
              <EditorPanel code={code} onCodeChange={setCode} />
            </div>
          </Panel>
          <PanelResizeHandle className="resize-handle" />

          {/* SÜTUN 3: ÇIKTI (Oran: 5) - DİNAMİK İÇERİK */}
          <Panel defaultSize={40} minSize={30} order={3}>
            <div className="panel-card output-card">
              {runMode === 'gui' ? (
                <PanelGroup direction="vertical">
                  <Panel defaultSize={70} minSize={25}>{renderVncOutput()}</Panel>
                  <PanelResizeHandle className="resize-handle" />
                  <Panel defaultSize={30} minSize={20}>{renderTerminal()}</Panel>
                </PanelGroup>
              ) : (
                renderTerminal()
              )}
            </div>
          </Panel>

        </PanelGroup>
      </div>
    </div>
  );
}

export default App;