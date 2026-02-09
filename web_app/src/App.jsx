import React, { useEffect, useState, useRef } from 'react';
import { eegSocket } from './services/socket';
import {
  Activity,
  Settings,
  Play,
  Square,
  Zap,
  Download,
  FileUp,
  Cpu,
  Radio,
  Waves,
  LayoutDashboard,
  Brain,
  AlertTriangle,
  Timer,
  Terminal,
  Server as ServerIcon,
  Cable,
  CheckCircle2,
  XCircle
} from 'lucide-react';

// --- HELPER: API URL ---
const getApiUrl = (path) => {
  if (import.meta.env.VITE_API_URL) {
    return `${import.meta.env.VITE_API_URL}${path}`;
  }
  return `http://${window.location.hostname}:8000${path}`;
};

// --- COMPONENT: Simple Oscilloscope ---
const SimpleOscilloscope = ({ data, channels = 8 }) => {
  const canvasRef = useRef(null);
  const bufferRef = useRef([]);
  const BUFFER_SIZE = 500; // 2 seconds at 250Hz approx

  useEffect(() => {
    // Init buffer
    bufferRef.current = Array(channels).fill(0).map(() => Array(BUFFER_SIZE).fill(0));
  }, [channels]);

  useEffect(() => {
    if (!data || !data.samples) return;

    const newSamples = data.samples;
    const buffer = bufferRef.current;

    // Append new data
    newSamples.forEach(sampleVec => {
      sampleVec.forEach((val, chIdx) => {
        if (buffer[chIdx]) {
          buffer[chIdx].push(val);
          if (buffer[chIdx].length > BUFFER_SIZE) buffer[chIdx].shift();
        }
      });
    });

    // Draw
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;

    // Layout config
    const padding = { top: 20, right: 30, bottom: 40, left: 60 };
    const chartWidth = width - padding.left - padding.right;
    const chartHeight = height - padding.top - padding.bottom;

    // Background
    ctx.fillStyle = '#0f172a'; // Slate-900
    ctx.fillRect(0, 0, width, height);

    // Draw Axis Labels
    ctx.fillStyle = '#94a3b8'; // Slate-400
    ctx.font = '12px monospace';
    ctx.textAlign = 'center';

    // X-Axis Label
    ctx.fillText("Time (samples)", padding.left + chartWidth / 2, height - 10);

    // Y-Axis Label
    ctx.save();
    ctx.translate(15, padding.top + chartHeight / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.textAlign = 'center';
    ctx.fillText("Amplitude (uV)", 0, 0);
    ctx.restore();

    // Clip to chart area for lines
    ctx.save();
    ctx.beginPath();
    ctx.rect(padding.left, padding.top, chartWidth, chartHeight);
    ctx.clip();

    // Grid lines
    ctx.strokeStyle = '#1e293b'; // Slate-800
    ctx.lineWidth = 1;
    ctx.beginPath();
    // Vertical lines
    for (let i = 0; i < chartWidth; i += 50) {
      ctx.moveTo(padding.left + i, padding.top);
      ctx.lineTo(padding.left + i, padding.top + chartHeight);
    }
    // Horizontal lines
    for (let i = 0; i < chartHeight; i += 50) {
      ctx.moveTo(padding.left, padding.top + i);
      ctx.lineTo(padding.left + chartWidth, padding.top + i);
    }
    ctx.stroke();

    ctx.lineWidth = 2;
    const chHeight = chartHeight / channels;

    buffer.forEach((chData, i) => {
      ctx.beginPath();
      // Gradient color scheme for channels
      const hue = 200 + (i * 10) % 60; // Blue/Cyan/Teal range
      ctx.strokeStyle = `hsl(${hue}, 80%, 60%)`;

      const yOffset = padding.top + i * chHeight + chHeight / 2;

      ctx.beginPath();
      for (let j = 0; j < chData.length; j++) {
        const x = padding.left + (j / BUFFER_SIZE) * chartWidth;
        // Scale: assume +/- 50uV is decent range
        const y = yOffset - (chData[j] * 0.5);
        if (j === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
    });

    ctx.restore(); // Remove clip

  }, [data, channels]);

  return (
    <div className="w-full h-full rounded-xl overflow-hidden shadow-inner border border-slate-700 bg-slate-900 relative">
      <canvas ref={canvasRef} width={1200} height={600} className="w-full h-full object-fill" />
      <div className="absolute top-2 right-2 px-2 py-1 bg-slate-800/80 rounded text-xs text-slate-400 font-mono">
        {channels} CH / 250Hz
      </div>
    </div>
  );
};


// --- COMPONENT: Artifact Panel ---
const ArtifactPanel = ({ totalChannels = 8 }) => {
  const [artifacts, setArtifacts] = useState({
    EMG: { active: false, duration: 1.0, amplitude: 20, mode: 'random', channels: '', count: 2 },
    PowerLine: { active: false, duration: 5.0, amplitude: 10, mode: 'all', channels: '', count: 8 },
    EyeBlink: { active: false, duration: 0.4, amplitude: 100, mode: 'random', channels: '', count: 1 },
    ElectrodePop: { active: false, duration: 0.2, amplitude: 200, mode: 'random', channels: '', count: 1 },
    HeadMovement: { active: false, duration: 2.0, amplitude: 50, mode: 'all', channels: '', count: 8 }
  });

  const [lastAction, setLastAction] = useState(null);

  const updateArt = (type, field, val) => {
    setArtifacts(prev => ({
      ...prev,
      [type]: { ...prev[type], [field]: val }
    }));
  };

  const toggleArt = (type) => {
    updateArt(type, 'active', !artifacts[type].active);
  };

  const resolveChannels = (art) => {
    if (art.mode === 'all') return Array.from({ length: totalChannels }, (_, i) => i);
    if (art.mode === 'specific') return art.channels.split(',').map(s => parseInt(s.trim())).filter(n => !isNaN(n));
    if (art.mode === 'random') {
      const count = Math.min(art.count, totalChannels);
      const indices = new Set();
      while (indices.size < count) indices.add(Math.floor(Math.random() * totalChannels));
      return Array.from(indices);
    }
    return [];
  };

  const triggerArtifact = async (type) => {
    const art = artifacts[type];
    const channels = resolveChannels(art);

    if (channels.length === 0) {
      alert("No channels selected for " + type);
      return;
    }

    try {
      await fetch(getApiUrl('/artifact'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          type: type,
          duration: parseFloat(art.duration),
          channels: channels,
          params: { amplitude: parseFloat(art.amplitude) }
        })
      });
      setLastAction(`Inserted ${type} on ${channels.length} channels`);
      setTimeout(() => setLastAction(null), 3000);
    } catch (e) {
      console.error(e);
      alert("Failed to insert artifact");
    }
  };

  const exportBatch = async () => {
    const duration = prompt("Recording Duration (seconds):", "10");
    if (!duration) return;

    const exportArtifacts = [];
    Object.keys(artifacts).forEach(type => {
      const art = artifacts[type];
      if (art.active) {
        exportArtifacts.push({
          type: type,
          start_time: 1.0, // Default start at 1s for batch
          duration: parseFloat(art.duration),
          channels: resolveChannels(art),
          params: { amplitude: parseFloat(art.amplitude) }
        });
      }
    });

    try {
      const res = await fetch(getApiUrl('/export'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          duration: parseFloat(duration),
          artifacts: exportArtifacts
        })
      });

      if (res.ok) {
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = "eeg_export_artifacts.csv";
        a.click();
      } else {
        alert("Export failed");
      }
    } catch (e) {
      console.error(e);
      alert("Export error");
    }
  };

  return (
    <div className="bg-slate-800 rounded-xl p-6 shadow-lg border border-slate-700">
      <div className="flex justify-between items-center mb-6">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-purple-500/20 rounded-lg text-purple-400">
            <Zap size={24} />
          </div>
          <div>
            <h2 className="text-xl font-bold text-slate-100">Artifact Injection Lab</h2>
            <p className="text-xs text-slate-400">Configure and inject noise models</p>
          </div>
        </div>
        <button
          onClick={exportBatch}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-500 rounded-lg font-semibold text-sm transition-colors"
        >
          <Download size={16} />
          Export Batch CSV
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
        {Object.keys(artifacts).map(type => {
          const art = artifacts[type];
          return (
            <div key={type} className={`relative group transition-all duration-200 border rounded-xl p-4 ${art.active ? 'border-purple-500 bg-purple-900/10' : 'border-slate-700 bg-slate-900/50'}`}>

              {/* Header */}
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={art.active}
                    onChange={() => toggleArt(type)}
                    className="w-4 h-4 rounded border-slate-600 text-purple-600 focus:ring-purple-500 bg-slate-800"
                  />
                  <span className={`font-semibold text-sm ${art.active ? 'text-purple-300' : 'text-slate-400'}`}>{type}</span>
                </div>
              </div>

              {/* Controls */}
              <div className={`space-y-3 transition-opacity ${art.active ? 'opacity-100' : 'opacity-40 pointer-events-none'}`}>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block text-[10px] uppercase text-slate-500 mb-1">Dur (s)</label>
                    <input type="number" value={art.duration} step="0.1"
                      onChange={e => updateArt(type, 'duration', e.target.value)}
                      className="w-full bg-slate-800 border border-slate-700 p-1.5 rounded text-xs text-slate-200 focus:border-purple-500 outline-none" />
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase text-slate-500 mb-1">Amp (uV)</label>
                    <input type="number" value={art.amplitude}
                      onChange={e => updateArt(type, 'amplitude', e.target.value)}
                      className="w-full bg-slate-800 border border-slate-700 p-1.5 rounded text-xs text-slate-200 focus:border-purple-500 outline-none" />
                  </div>
                </div>

                <div>
                  <label className="block text-[10px] uppercase text-slate-500 mb-1">Target</label>
                  <select value={art.mode} onChange={e => updateArt(type, 'mode', e.target.value)}
                    className="w-full bg-slate-800 border border-slate-700 p-1.5 rounded text-xs text-slate-200 focus:border-purple-500 outline-none">
                    <option value="all">All Channels</option>
                    <option value="random">Random Subset</option>
                    <option value="specific">Specific IDs</option>
                  </select>
                </div>

                {art.mode === 'random' && (
                  <div>
                    <label className="block text-[10px] uppercase text-slate-500 mb-1">Count</label>
                    <input type="number" value={art.count} onChange={e => updateArt(type, 'count', e.target.value)}
                      className="w-full bg-slate-800 border border-slate-700 p-1.5 rounded text-xs text-slate-200 focus:border-purple-500 outline-none" />
                  </div>
                )}
                {art.mode === 'specific' && (
                  <div>
                    <label className="block text-[10px] uppercase text-slate-500 mb-1">Indices</label>
                    <input type="text" value={art.channels} placeholder="0, 1, 5" onChange={e => updateArt(type, 'channels', e.target.value)}
                      className="w-full bg-slate-800 border border-slate-700 p-1.5 rounded text-xs text-slate-200 focus:border-purple-500 outline-none" />
                  </div>
                )}
              </div>

              {/* Action Button */}
              <button
                onClick={() => triggerArtifact(type)}
                disabled={!art.active}
                className="w-full mt-4 py-2 bg-purple-600 hover:bg-purple-500 disabled:opacity-50 disabled:cursor-not-allowed rounded text-xs font-bold text-white transition-colors"
              >
                INJECT NOW
              </button>
            </div>
          );
        })}
      </div>

      <div className="mt-4 h-6">
        {lastAction && (
          <div className="text-xs font-mono text-green-400 flex items-center gap-2 animate-pulse">
            <Activity size={12} />
            {lastAction}
          </div>
        )}
      </div>
    </div>
  );
};


// --- COMPONENT: Bandpower Graph ---
const BandpowerGraph = ({ config, data }) => {
  const canvasRef = useRef(null);
  const bands = [
    { name: 'Delta', freq: '0.5-4Hz', color: '#6366f1', key: 'delta_amp' },
    { name: 'Theta', freq: '4-8Hz', color: '#0ea5e9', key: 'theta_amp' },
    { name: 'Alpha', freq: '8-13Hz', color: '#10b981', key: 'alpha_amp' },
    { name: 'Beta', freq: '13-30Hz', color: '#f59e0b', key: 'beta_amp' },
    { name: 'Gamma', freq: '30-100Hz', color: '#ec4899', key: 'gamma_amp' }
  ];

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;

    const render = () => {
      ctx.clearRect(0, 0, width, height);

      const padding = 40;
      const chartWidth = width - padding * 2;
      const chartHeight = height - padding * 2;
      const barWidth = chartWidth / bands.length - 20;

      // Draw Grid
      ctx.strokeStyle = '#334155';
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let i = 0; i <= 5; i++) {
        const y = padding + (chartHeight / 5) * i;
        ctx.moveTo(padding, y);
        ctx.lineTo(width - padding, y);

        ctx.fillStyle = '#64748b';
        ctx.font = '10px sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText(`${100 - i * 20}`, padding - 5, y + 3);
      }
      ctx.stroke();

      // Draw Bars
      bands.forEach((band, i) => {
        const x = padding + i * (chartWidth / bands.length) + 10;
        const val = config[band.key] || 0;
        // Normalize: assume 100uV is 100% height for now
        const barHeight = (val / 100) * chartHeight;

        // Shadow/Glow
        ctx.shadowBlur = 10;
        ctx.shadowColor = band.color + '44';

        const gradient = ctx.createLinearGradient(0, height - padding, 0, height - padding - barHeight);
        gradient.addColorStop(0, band.color + '22');
        gradient.addColorStop(1, band.color);

        ctx.fillStyle = gradient;
        ctx.fillRect(x, height - padding - barHeight, barWidth, barHeight);

        // Top cap
        ctx.fillStyle = band.color;
        ctx.fillRect(x, height - padding - barHeight, barWidth, 2);

        // Labels
        ctx.shadowBlur = 0;
        ctx.fillStyle = '#f1f5f9';
        ctx.font = 'bold 12px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(band.name, x + barWidth / 2, height - padding + 15);

        ctx.fillStyle = '#64748b';
        ctx.font = '10px sans-serif';
        ctx.fillText(band.freq, x + barWidth / 2, height - padding + 28);

        ctx.fillStyle = band.color;
        ctx.fillText(`${val.toFixed(1)} uV`, x + barWidth / 2, height - padding - barHeight - 10);
      });
    };

    render();
  }, [config, bands]);

  return (
    <div className="bg-slate-900 rounded-xl p-4 border border-slate-700 h-full flex flex-col relative group">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-bold text-slate-300 flex items-center gap-2">
          <Activity size={16} className="text-blue-400" /> Real-time Bandpower Distribution
        </h3>
        <span className="text-[10px] text-slate-500 font-mono">μVrms / Frequency Band</span>
      </div>
      <div className="flex-1 relative">
        <canvas ref={canvasRef} width={600} height={300} className="w-full h-full object-contain" />
      </div>
      <div className="absolute inset-0 bg-blue-500/0 group-hover:bg-blue-500/5 transition-colors pointer-events-none rounded-xl" />

      {/* Legend Tooltip logic is embedded in UI if needed, but simple labels are fine */}
    </div>
  );
};


// --- COMPONENT: Simulation Lab Panel ---
const SimulationLabPanel = ({ onStateChange }) => {
  const [activeMode, setActiveMode] = useState('baseline');
  const [isProcessing, setIsProcessing] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const timerRef = useRef(null);

  useEffect(() => {
    if (activeMode !== 'baseline') {
      timerRef.current = setInterval(() => setElapsed(e => e + 1), 1000);
    } else {
      clearInterval(timerRef.current);
      setElapsed(0);
    }
    return () => clearInterval(timerRef.current);
  }, [activeMode]);

  const startSim = async (mode) => {
    setIsProcessing(true);
    try {
      const res = await fetch(getApiUrl('/simulation/start'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode })
      });
      const json = await res.json();
      if (json.status === 'ok') {
        setActiveMode(mode);
        // Sync global config
        onStateChange(json.state);
      }
    } catch (e) {
      console.error(e);
      alert("Failed to start simulation");
    } finally {
      setTimeout(() => setIsProcessing(false), 500); // Smooth transition duration
    }
  };

  const stopSim = async () => {
    setIsProcessing(true);
    try {
      const res = await fetch(getApiUrl('/simulation/stop'), { method: 'POST' });
      const json = await res.json();
      setActiveMode('baseline');
      onStateChange(json.state);
    } catch (e) {
      console.error(e);
    } finally {
      setTimeout(() => setIsProcessing(false), 500);
    }
  };

  const modes = [
    { id: 'deep_sleep', label: 'Deep Sleep', color: 'bg-indigo-600', icon: <Waves size={16} />, desc: 'Dominant Delta waves (0.5-4Hz)', technical: 'N3 Stage: High Voltage Slow Waves (>75uV)' },
    { id: 'light_sleep', label: 'Light Sleep', color: 'bg-sky-600', icon: <Waves size={16} />, desc: 'Theta waves + Spindles', technical: 'N1/N2 Stage: 4-8Hz activity with Vertex sharps' },
    { id: 'anesthesia', label: 'Anesthesia', color: 'bg-slate-600', icon: <Activity size={16} />, desc: 'Burst Suppression pattern', technical: 'Isoelectric periods separated by high-freq bursts' },
    { id: 'seizure', label: 'Seizure', color: 'bg-red-600', icon: <AlertTriangle size={16} />, desc: '3Hz Spike-and-Wave', technical: 'Generalized hypersynchronous neuronal discharge' },
  ];

  return (
    <div className="bg-slate-800 rounded-xl p-6 shadow-lg border border-slate-700 relative overflow-hidden">
      {isProcessing && (
        <div className="absolute inset-0 bg-slate-900/60 backdrop-blur-[2px] z-20 flex items-center justify-center transition-all">
          <div className="flex flex-col items-center gap-3">
            <div className="w-8 h-8 border-2 border-pink-500 border-t-transparent rounded-full animate-spin" />
            <span className="text-xs font-bold text-pink-400 tracking-widest uppercase">Configuring Signal Bands...</span>
          </div>
        </div>
      )}

      <div className="flex justify-between items-center mb-6">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-pink-500/20 rounded-lg text-pink-400 shadow-inner">
            <Brain size={24} />
          </div>
          <div>
            <h2 className="text-xl font-bold text-slate-100">Neurological State Lab</h2>
            <p className="text-xs text-slate-400">Simulate pathological & physiological states</p>
          </div>
        </div>

        {activeMode !== 'baseline' && (
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2 text-pink-400 font-mono text-sm bg-pink-900/20 px-4 py-1.5 rounded-full border border-pink-500/30 shadow-lg shadow-pink-900/20 animate-pulse">
              <Timer size={14} />
              <span>{Math.floor(elapsed / 60).toString().padStart(2, '0')}:{(elapsed % 60).toString().padStart(2, '0')}</span>
            </div>
            <button
              onClick={stopSim}
              className="px-6 py-2 bg-slate-700 hover:bg-slate-600 border border-slate-500 text-white rounded-lg text-xs font-bold transition-all shadow-lg active:scale-95"
            >
              RESET TO BASELINE
            </button>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {modes.map(mode => (
          <button
            key={mode.id}
            onClick={() => startSim(mode.id)}
            title={mode.technical}
            className={`relative overflow-hidden group p-5 rounded-xl border transition-all duration-300 text-left active:scale-[0.98]
              ${activeMode === mode.id
                ? 'border-pink-500 bg-pink-950/20 ring-1 ring-pink-500/50 shadow-lg shadow-pink-900/20 p-6'
                : 'border-slate-700 bg-slate-900/50 hover:border-slate-600 hover:bg-slate-800'
              }`}
          >
            <div className={`absolute inset-0 opacity-0 group-hover:opacity-10 transition-opacity ${mode.color}`} />

            <div className="flex items-center justify-between mb-3">
              <span className={`p-2.5 rounded-lg transition-colors ${activeMode === mode.id ? 'bg-pink-500 text-white shadow-lg' : 'bg-slate-800 text-slate-400'}`}>
                {mode.icon}
              </span>
              {activeMode === mode.id && <span className="flex h-2.5 w-2.5 rounded-full bg-pink-500 animate-pulse shadow-[0_0_8px_#ec4899]" />}
            </div>

            <h3 className={`font-bold text-lg mb-1 transition-colors ${activeMode === mode.id ? 'text-pink-300' : 'text-slate-200'}`}>
              {mode.label}
            </h3>
            <p className="text-[11px] text-slate-400 leading-snug mb-2">
              {mode.desc}
            </p>
            <div className="h-0.5 w-full bg-slate-700 rounded-full overflow-hidden">
              <div className={`h-full transition-all duration-1000 ${activeMode === mode.id ? 'w-full ' + mode.color : 'w-0'}`} />
            </div>
          </button>
        ))}
      </div>
    </div>
  );
};


// --- COMPONENT: Transmission Settings Panel ---
const TransmissionSettingsPanel = ({ transmission, onUpdate, onTest }) => {
  const [localConfig, setLocalConfig] = useState(transmission);
  const [testResult, setTestResult] = useState(null);
  const [isTesting, setIsTesting] = useState(false);

  useEffect(() => {
    setLocalConfig(transmission);
  }, [transmission]);

  const handleUpdate = (field, value, protocol = null) => {
    let newConfig = { ...localConfig };
    if (protocol) {
      newConfig[protocol] = { ...newConfig[protocol], [field]: value };
    } else {
      newConfig[field] = value;
    }
    setLocalConfig(newConfig);
    onUpdate(newConfig);
  };

  const runTest = async () => {
    setIsTesting(true);
    setTestResult(null);
    try {
      const res = await onTest(localConfig);
      setTestResult({ success: res.status === 'success', message: res.message });
    } catch (e) {
      setTestResult({ success: false, message: 'Test failed to execute' });
    } finally {
      setIsTesting(false);
    }
  };

  return (
    <div className="bg-slate-800 rounded-xl p-6 shadow-lg border border-slate-700 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-blue-500/20 rounded-lg text-blue-400">
            <Radio size={24} />
          </div>
          <div>
            <h2 className="text-xl font-bold text-slate-100">Transmission Output</h2>
            <p className="text-xs text-slate-400">Export data to Raspberry Pi / External Broker</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className={`h-2 w-2 rounded-full ${transmission.status === 'CONNECTED' ? 'bg-emerald-500' : transmission.status === 'ERROR' ? 'bg-red-500' : 'bg-slate-500'}`} />
          <span className={`text-[10px] font-bold ${transmission.status === 'CONNECTED' ? 'text-emerald-400' : transmission.status === 'ERROR' ? 'text-red-400' : 'text-slate-400'}`}>
            {transmission.status}
          </span>
        </div>
      </div>

      <div className="space-y-4">
        {/* Toggle & Protocol Selection */}
        <div className="flex items-center justify-between p-4 bg-slate-900/50 rounded-xl border border-slate-700">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={localConfig.active}
                onChange={(e) => handleUpdate('active', e.target.checked)}
                className="w-4 h-4 rounded border-slate-600 text-blue-600 focus:ring-blue-500 bg-slate-800"
              />
              <span className="text-sm font-bold text-slate-200 uppercase tracking-wider">Active Stream</span>
            </div>
            <div className="h-6 w-px bg-slate-700 mx-2" />
            <div className="flex bg-slate-800 p-1 rounded-lg">
              <button
                onClick={() => handleUpdate('protocol', 'mqtt')}
                className={`px-3 py-1.5 rounded-md text-xs font-bold transition-all ${localConfig.protocol === 'mqtt' ? 'bg-blue-600 text-white shadow' : 'text-slate-500 hover:text-slate-300'}`}
              >
                MQTT
              </button>
              <button
                onClick={() => handleUpdate('protocol', 'uart')}
                className={`px-3 py-1.5 rounded-md text-xs font-bold transition-all ${localConfig.protocol === 'uart' ? 'bg-blue-600 text-white shadow' : 'text-slate-500 hover:text-slate-300'}`}
              >
                UART
              </button>
            </div>
          </div>
        </div>

        {/* Configuration Forms */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 p-4 border border-slate-700 rounded-xl bg-slate-900/30">
          {localConfig.protocol === 'mqtt' ? (
            <>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-500 mb-2">Broker Host</label>
                <div className="flex items-center gap-2 bg-slate-800 p-2 rounded-lg border border-slate-700 focus-within:border-blue-500">
                  <ServerIcon size={14} className="text-slate-500" />
                  <input
                    type="text"
                    value={localConfig.mqtt.host}
                    onChange={(e) => handleUpdate('host', e.target.value, 'mqtt')}
                    className="w-full bg-transparent text-sm text-slate-200 outline-none"
                    placeholder="localhost"
                  />
                </div>
              </div>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-500 mb-2">Port</label>
                <input
                  type="number"
                  value={localConfig.mqtt.port}
                  onChange={(e) => handleUpdate('port', parseInt(e.target.value), 'mqtt')}
                  className="w-full bg-slate-800 border border-slate-700 p-2 rounded-lg text-sm text-slate-200 focus:border-blue-500 outline-none"
                  placeholder="1883"
                />
              </div>
              <div className="md:col-span-2">
                <label className="block text-[10px] uppercase font-bold text-slate-500 mb-2">Base Topic</label>
                <div className="flex items-center gap-2 bg-slate-800 p-2 rounded-lg border border-slate-700 focus-within:border-blue-500">
                  <Terminal size={14} className="text-slate-500" />
                  <input
                    type="text"
                    value={localConfig.mqtt.topic}
                    onChange={(e) => handleUpdate('topic', e.target.value, 'mqtt')}
                    className="w-full bg-transparent text-sm font-mono text-slate-200 outline-none"
                    placeholder="brainvigil/eeg/data"
                  />
                </div>
              </div>
            </>
          ) : (
            <>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-500 mb-2">Serial Port Path</label>
                <div className="flex items-center gap-2 bg-slate-800 p-2 rounded-lg border border-slate-700 focus-within:border-blue-500">
                  <Cable size={14} className="text-slate-500" />
                  <input
                    type="text"
                    value={localConfig.uart.port}
                    onChange={(e) => handleUpdate('port', e.target.value, 'uart')}
                    className="w-full bg-transparent text-sm text-slate-200 outline-none"
                    placeholder="/dev/ttyAMA0 or COM3"
                  />
                </div>
              </div>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-500 mb-2">Baud Rate</label>
                <select
                  value={localConfig.uart.baudrate}
                  onChange={(e) => handleUpdate('baudrate', parseInt(e.target.value), 'uart')}
                  className="w-full bg-slate-800 border border-slate-700 p-2 rounded-lg text-sm text-slate-200 focus:border-blue-500 outline-none"
                >
                  {[9600, 19200, 38400, 57600, 115200, 230400, 460800, 921600].map(rate => (
                    <option key={rate} value={rate}>{rate}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-500 mb-2">Parity</label>
                <select
                  value={localConfig.uart.parity}
                  onChange={(e) => handleUpdate('parity', e.target.value, 'uart')}
                  className="w-full bg-slate-800 border border-slate-700 p-2 rounded-lg text-sm text-slate-200 focus:border-blue-500 outline-none"
                >
                  <option value="N">None</option>
                  <option value="E">Even</option>
                  <option value="O">Odd</option>
                </select>
              </div>
              <div>
                <label className="block text-[10px] uppercase font-bold text-slate-500 mb-2">Stop Bits</label>
                <select
                  value={localConfig.uart.stopbits}
                  onChange={(e) => handleUpdate('stopbits', parseInt(e.target.value), 'uart')}
                  className="w-full bg-slate-800 border border-slate-700 p-2 rounded-lg text-sm text-slate-200 focus:border-blue-500 outline-none"
                >
                  <option value="1">1</option>
                  <option value="2">2</option>
                </select>
              </div>
            </>
          )}
        </div>

        {/* Action Buttons & Status */}
        <div className="flex items-center gap-4">
          <button
            onClick={runTest}
            disabled={isTesting}
            className="flex-1 py-3 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 rounded-xl font-bold text-sm text-slate-200 transition-all flex items-center justify-center gap-2"
          >
            {isTesting ? (
              <div className="w-4 h-4 border-2 border-slate-400 border-t-transparent rounded-full animate-spin" />
            ) : (
              <CheckCircle2 size={16} />
            )}
            TEST CONNECTION
          </button>
        </div>

        {testResult && (
          <div className={`p-4 rounded-xl border flex items-center gap-3 animate-in fade-in slide-in-from-top-2 duration-300 ${testResult.success ? 'bg-emerald-900/20 border-emerald-900/50 text-emerald-400' : 'bg-red-900/20 border-red-900/50 text-red-400'}`}>
            {testResult.success ? <CheckCircle2 size={18} /> : <XCircle size={18} />}
            <span className="text-xs font-medium">{testResult.message}</span>
          </div>
        )}
      </div>
    </div>
  );
};


// --- MAIN APP ---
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
    noise_amp: 5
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
      <div className="w-80 bg-slate-900 border-r border-slate-800 flex flex-col p-6 overflow-y-auto z-10">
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
        <main className="flex-1 overflow-y-auto p-8 space-y-6">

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
          <ArtifactPanel totalChannels={config.channels || 8} />

          {/* TRANSMISSION SETTINGS */}
          <TransmissionSettingsPanel
            transmission={transmission}
            onUpdate={updateTransmission}
            onTest={testTransmission}
          />

          {/* SIMULATION LAB */}
          <SimulationLabPanel onStateChange={setConfig} />

        </main>
      </div>
    </div>
  );
}

export default App;
