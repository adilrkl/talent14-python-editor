import React from 'react';
import AceEditor from 'react-ace';
import 'ace-builds/src-noconflict/mode-python';
import 'ace-builds/src-noconflict/theme-monokai';
import 'ace-builds/src-noconflict/ext-language_tools';

function EditorPanel({ code, onCodeChange }) {
  return (
    <div className="editor-panel" role="region" aria-label="Kod editörü" style={{ flex: 1, display: 'flex', minHeight: 0 }}>
      <AceEditor
        mode="python"
        theme="monokai"
        onChange={onCodeChange}
        value={code}
        width="100%"
        height="100%"
        fontSize={16}
        style={{ flex: 1 }}
        setOptions={{ 
          enableBasicAutocompletion: true, 
          enableLiveAutocompletion: true, 
          enableSnippets: true,
          showPrintMargin: false,
          highlightActiveLine: true
        }}
      />
    </div>
  );
}

export default EditorPanel;