import React, { useEffect, useState } from 'react';
import { eegSocket } from './services/socket';
import {
  Activity,
  Settings,
  Play,
  Square,
  FileUp,
  Cpu,
  Radio,
  Waves,
  LayoutDashboard
} from 'lucide-react';

// Import Extracted Components
import SimpleOscilloscope from './components/SimpleOscilloscope';
import BandpowerGraph from './components/BandpowerGraph';
import ArtifactPanel from './components/ArtifactPanel';
import TransmissionSettingsPanel from './components/TransmissionSettingsPanel';
import SimulationLabPanel from './components/SimulationLabPanel';

// --- HELPER: API URL ---
const getApiUrl = (path) => {
  if (import.meta.env.VITE_API_URL) {
    return `${import.meta.env.VITE_API_URL}${path}`;
  }
  return `http://${window.location.hostname}:8000${path}`;
};

function App() {
  const [config, setConfig] = useState({
    running: false,
    mode: 'synthetic',
    file_path: '',
    alpha_amp: 10,
    beta_amp: 10,
    delta_amp: 10,
    theta_amp: 10,
    gamma_amp: 10,
    noise_amp: 5,
    channels: 8,
    rate: 250
  });

  const [status, setStatus] = useState('DISCONNECTED');
  const [data, setData] = useState(null);
  const [transmission, setTransmission] = useState({
    active: false,
    protocol: 'mqtt',
    status: 'DISCONNECTED',
    mqtt: { host: 'localhost', port: 1883, topic: 'brainvigil/eeg/data' },
    uart: { port: 'COM3', baudrate: 115200, databits: 8, parity: 'N', stopbits: 1 }
  });

  // 1. Initial Load
  useEffect(() => {
    fetch(getApiUrl('/status'))
      .then(res => res.json())
      .then(json => {
        setConfig(json);
        if (json.transmission) setTransmission(json.transmission);
      })
      .catch(err => console.error("Failed to fetch status:", err));
  }, []);

  // 2. WebSocket
  useEffect(() => {
    eegSocket.connect();

    const unsubStatus = eegSocket.onStatusChange(isConnected => {
      setStatus(isConnected ? 'CONNECTED' : 'DISCONNECTED');
    });

    const unsubData = eegSocket.subscribe(incoming => {
      setData(incoming);
    });

    return () => {
      unsubStatus();
      unsubData();
      eegSocket.disconnect();
    };
  }, []);

  // 3. Control Handlers
  const updateConfig = async (newConfig) => {
    setConfig(newConfig);
    try {
      await fetch(getApiUrl('/control'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'update', params: newConfig })
      });
    } catch (err) {
      console.error("Failed to update config:", err);
    }
  };

  const toggleRun = async () => {
    const action = config.running ? 'stop' : 'start';
    try {
      await fetch(getApiUrl('/control'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action })
      });
      updateConfig({ ...config, running: !config.running });
    } catch (err) {
      console.error("Failed to toggle run:", err);
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);
    try {
      const res = await fetch(getApiUrl('/upload'), { method: 'POST', body: formData });
      const json = await res.json();
      if (json.status === 'ok') {
        alert("Upload Successful");
        setConfig(json.state);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const updateTransmission = async (newTransmission) => {
    setTransmission(newTransmission);
    try {
      await fetch(getApiUrl('/transmission/update'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newTransmission)
      });
    } catch (err) {
      console.error("Failed to update transmission:", err);
    }
  };

  const testTransmission = async (config) => {
    const res = await fetch(getApiUrl('/transmission/test'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config)
    });
    return await res.json();
  };

  return (
    <div className="flex h-screen bg-slate-950 text-slate-100 font-sans overflow-hidden">

      {/* SIDEBAR */}
      <div className="w-80 bg-slate-900 border-r border-slate-800 flex flex-col p-6 overflow-y-auto z-10 custom-scrollbar">
        {/* BRAND */}
        <div className="flex items-center gap-3 mb-8">
          <div className="w-10 h-10 bg-blue-600 rounded-xl flex items-center justify-center shadow-lg shadow-blue-900/20">
            <Activity className="text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white">BrainVigil</h1>
            <div className="text-[10px] font-mono text-slate-500">CLINICAL SIMULATOR</div>
          </div>
        </div>

        {/* STATUS CARD */}
        <div className={`mb-6 p-4 rounded-xl border ${status === 'CONNECTED' ? 'bg-emerald-900/10 border-emerald-900/50' : 'bg-red-900/10 border-red-900/50'}`}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-bold text-slate-400 uppercase">System Status</span>
            <span className={`flex h-2 w-2 rounded-full ${status === 'CONNECTED' ? 'bg-emerald-500' : 'bg-red-500'}`} />
          </div>
          <div className={`text-sm font-medium ${status === 'CONNECTED' ? 'text-emerald-400' : 'text-red-400'}`}>
            {status}
          </div>
        </div>

        {/* MAIN ACTION */}
        <button
          onClick={toggleRun}
          className={`w-full py-4 rounded-xl font-bold flex items-center justify-center gap-3 transition-all shadow-lg mb-8 ${config.running
            ? 'bg-red-500/10 text-red-400 border border-red-500/50 hover:bg-red-500/20'
            : 'bg-blue-600 text-white hover:bg-blue-500 shadow-blue-900/50'}`}
        >
          {config.running ? <Square size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" />}
          {config.running ? 'STOP SIMULATION' : 'START SIMULATION'}
        </button>

        {/* CONFIGURATION */}
        <div className="space-y-6">
          <div>
            <h3 className="text-xs font-bold text-slate-500 uppercase mb-4 flex items-center gap-2">
              <Settings size={14} /> Global Config
            </h3>

            {/* Channel Count */}
            <div className="mb-4">
              <label className="block text-sm text-slate-300 mb-2">Electrodes (Channels)</label>
              <div className="relative">
                <input
                  type="number"
                  min="1" max="128"
                  value={config.channels || 8}
                  onChange={(e) => updateConfig({ ...config, channels: parseInt(e.target.value) || 8 })}
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg p-2.5 text-sm focus:border-blue-500 outline-none transition-colors"
                />
              </div>
            </div>

            {/* Sampling Rate */}
            <div className="mb-4">
              <label className="block text-sm text-slate-300 mb-2">Sampling Rate (Hz)</label>
              <select
                value={config.rate || 250}
                onChange={(e) => updateConfig({ ...config, rate: parseInt(e.target.value) })}
                className="w-full bg-slate-800 border border-slate-700 rounded-lg p-2.5 text-sm focus:border-blue-500 outline-none transition-colors"
              >
                <option value="250">250 Hz</option>
                <option value="500">500 Hz</option>
                <option value="1000">1000 Hz</option>
              </select>
            </div>

            {/* Mode Select */}
            <div className="bg-slate-800 p-1 rounded-lg flex mb-4">
              <button
                onClick={() => updateConfig({ ...config, mode: 'synthetic' })}
                className={`flex-1 py-2 rounded-md text-xs font-medium transition-all ${config.mode === 'synthetic' ? 'bg-slate-700 text-white shadow' : 'text-slate-400 hover:text-slate-200'}`}
              >
                Synthetic
              </button>
              <button
                onClick={() => updateConfig({ ...config, mode: 'file' })}
                className={`flex-1 py-2 rounded-md text-xs font-medium transition-all ${config.mode === 'file' ? 'bg-slate-700 text-white shadow' : 'text-slate-400 hover:text-slate-200'}`}
              >
                File Playback
              </button>
            </div>

            {config.mode === 'file' && (
              <div className="p-4 border border-dashed border-slate-700 rounded-lg bg-slate-800/50">
                <label className="flex flex-col items-center gap-2 cursor-pointer">
                  <FileUp size={20} className="text-slate-400" />
                  <span className="text-xs text-slate-400">Click to upload CSV</span>
                  <input type="file" className="hidden" onChange={handleFileUpload} />
                </label>
                {config.file_path && <div className="mt-2 text-[10px] text-slate-500 truncate">{config.file_path}</div>}
              </div>
            )}
          </div>

          {config.mode === 'synthetic' && (
            <div>
              <h3 className="text-xs font-bold text-slate-500 uppercase mb-4 flex items-center gap-2">
                <Waves size={14} /> Signal Bands
              </h3>
              {['delta_amp', 'theta_amp', 'alpha_amp', 'beta_amp', 'gamma_amp', 'noise_amp'].map(param => (
                <div key={param} className="mb-4">
                  <div className="flex justify-between mb-1">
                    <label className="text-xs text-slate-400 capitalize">{param.replace('_amp', '')}</label>
                    <span className="text-xs font-mono text-slate-500">{config[param]} uV</span>
                  </div>
                  <input
                    type="range"
                    min="0" max="100"
                    value={config[param] || 0}
                    onChange={(e) => updateConfig({ ...config, [param]: parseFloat(e.target.value) })}
                    className="w-full h-1.5 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-blue-500 transition-all duration-300 ease-in-out"
                  />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* MAIN CONTENT */}
      <div className="flex-1 flex flex-col h-screen overflow-hidden relative">

        {/* HEADER */}
        <header className="h-16 border-b border-slate-800 bg-slate-900/50 backdrop-blur-sm flex items-center justify-between px-8 z-10">
          <div className="flex items-center gap-4">
            <LayoutDashboard size={18} className="text-slate-400" />
            <span className="text-sm font-medium text-slate-300">Live Dashboard</span>
          </div>
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2 px-3 py-1.5 bg-slate-800 rounded-full border border-slate-700">
              <Cpu size={14} className="text-blue-400" />
              <span className="text-xs font-mono text-slate-300">{config.channels} CH Active</span>
            </div>
            <div className="flex items-center gap-2 px-3 py-1.5 bg-slate-800 rounded-full border border-slate-700">
              <Radio size={14} className="text-purple-400" />
              <span className="text-xs font-mono text-slate-300">{config.rate} Hz</span>
            </div>
          </div>
        </header>

        {/* SCROLLABLE AREA */}
        <main className="flex-1 overflow-y-auto p-8 space-y-6 custom-scrollbar">

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* OSCILLOSCOPE */}
            <div className="lg:col-span-2 h-[450px]">
              <SimpleOscilloscope data={data} channels={config.channels || 8} />
            </div>

            {/* BANDPOWER VISUALIZATION */}
            <div className="h-[450px]">
              <BandpowerGraph config={config} data={data} />
            </div>
          </div>

          {/* ARTIFACTS */}
          <ArtifactPanel totalChannels={config.channels || 8} getApiUrl={getApiUrl} />

          {/* TRANSMISSION SETTINGS */}
          <TransmissionSettingsPanel
            transmission={transmission}
            onUpdate={updateTransmission}
            onTest={testTransmission}
          />

          {/* SIMULATION LAB */}
          <SimulationLabPanel onStateChange={setConfig} getApiUrl={getApiUrl} />

        </main>
      </div>
    </div>
  );
}

export default App;
