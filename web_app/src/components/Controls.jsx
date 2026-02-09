
import React, { useRef } from 'react';
import { Play, Square, Power, Settings, FileText, Cpu, Disc, Upload } from 'lucide-react';

// Controls is now a PURE component. It just renders what it's given.
// onConfigChange(newConfig) -> updates parent state -> parent calls backend
const Controls = ({ config, onConfigChange, onToggleRun, onFileUpload }) => {
    const fileInputRef = useRef(null);

    // Helper to update a specific parameter
    const updateParam = (key, value) => {
        // If we are in 'file' mode, we might disable some updates, but let's allow flexibility
        // The parent (App.jsx) handles the logic of what to send to backend
        const newToken = { ...config, [key]: value };
        onConfigChange(newToken);
    };

    const handleModeChange = (newMode) => {
        updateParam('mode', newMode);
    };

    const handleFileChange = (e) => {
        updateParam('file_path', e.target.value);
    };

    const handleUploadClick = () => {
        fileInputRef.current?.click();
    };

    const onFileSelected = (e) => {
        const file = e.target.files[0];
        if (file && onFileUpload) {
            onFileUpload(file);
        }
    };

    // Safe defaults if config is null (during initial load)
    const mode = config?.mode || 'synthetic';
    const running = config?.running || false;
    const filePath = config?.file_path || '';
    const alpha = config?.alpha_amp || 0;
    const beta = config?.beta_amp || 0;
    const theta = config?.theta_amp || 0;
    const noise = config?.noise_amp || 0;

    return (
        <div className="flex flex-col h-full gap-6">
            <div className="flex items-center justify-between border-b border-white/10 pb-2">
                <h2 className="text-sm font-bold text-cyan-400 mono flex items-center gap-2">
                    <Settings size={14} /> CONTROL_PANEL
                </h2>
                <div className={`w-2 h-2 rounded-full ${running ? 'bg-green-500 shadow-[0_0_8px_#0f0]' : 'bg-red-900 border border-red-500'}`} />
            </div>

            {/* Main Activation */}
            <button
                onClick={onToggleRun}
                className={`w-full py-4 rounded-sm font-bold mono text-sm flex items-center justify-center gap-3 transition-all relative overflow-hidden group ${running
                        ? 'bg-red-900/20 text-red-500 border border-red-500/50 hover:bg-red-900/40'
                        : 'bg-green-900/20 text-green-400 border border-green-500/50 hover:bg-green-900/40'
                    }`}
            >
                <div className="absolute inset-0 bg-scanlines opacity-10 pointer-events-none"></div>
                {running ? <><Square size={16} /> ABORT_SIM</> : <><Play size={16} /> INITIALIZE</>}
            </button>

            {/* Mode Toggle */}
            <div className="flex bg-black/40 p-1 rounded-sm border border-white/10">
                <button
                    onClick={() => handleModeChange('synthetic')}
                    className={`flex-1 py-1 rounded-[2px] text-[10px] font-bold mono flex items-center justify-center gap-2 transition-all ${mode === 'synthetic' ? 'bg-cyan-700 text-white' : 'text-gray-500 hover:text-white'}`}
                >
                    <Cpu size={12} /> SYNTH
                </button>
                <button
                    onClick={() => handleModeChange('file')}
                    className={`flex-1 py-1 rounded-[2px] text-[10px] font-bold mono flex items-center justify-center gap-2 transition-all ${mode === 'file' ? 'bg-purple-700 text-white' : 'text-gray-500 hover:text-white'}`}
                >
                    <FileText size={12} /> FILE
                </button>
            </div>

            {mode === 'file' && (
                <div className="space-y-2 animate-in fade-in slide-in-from-top-1 duration-200">
                    <div className="space-y-1">
                        <label className="text-[10px] text-gray-500 mono">SOURCE_PATH</label>
                        <input
                            type="text"
                            value={filePath}
                            onChange={handleFileChange}
                            className="w-full bg-black/60 border border-white/10 rounded-sm px-2 py-1 text-xs mono text-purple-300 focus:outline-none focus:border-purple-500"
                        />
                    </div>
                    <div className="flex gap-2">
                        <button 
                            onClick={handleUploadClick}
                            className="flex-1 py-1 bg-purple-900/30 border border-purple-500/30 hover:bg-purple-900/50 rounded-sm text-[10px] text-purple-300 flex items-center justify-center gap-1 transition-colors"
                        >
                            <Upload size={12} /> UPLOAD CSV
                        </button>
                        <input 
                            type="file" 
                            ref={fileInputRef}
                            onChange={onFileSelected}
                            accept=".csv"
                            className="hidden"
                        />
                    </div>
                </div>
            )}

            {/* Faders */}
            <div className={`space-y-4 flex-1 overflow-y-auto transition-opacity duration-300 ${mode === 'file' ? 'opacity-30 pointer-events-none grayscale' : 'opacity-100'}`}>

                {/* Alpha */}
                <div className="space-y-1">
                    <div className="flex justify-between text-[10px] mono text-purple-400">
                        <span>ALPHA (8-13Hz)</span>
                        <span>{alpha}uV</span>
                    </div>
                    <input
                        type="range" min="0" max="100"
                        value={alpha}
                        onChange={(e) => updateParam('alpha_amp', parseFloat(e.target.value))}
                        className="accent-purple"
                    />
                </div>

                {/* Beta */}
                <div className="space-y-1">
                    <div className="flex justify-between text-[10px] mono text-cyan-400">
                        <span>BETA (13-30Hz)</span>
                        <span>{beta}uV</span>
                    </div>
                    <input
                        type="range" min="0" max="100"
                        value={beta}
                        onChange={(e) => updateParam('beta_amp', parseFloat(e.target.value))}
                    />
                </div>

                {/* Theta */}
                <div className="space-y-1">
                    <div className="flex justify-between text-[10px] mono text-orange-400">
                        <span>THETA (4-8Hz)</span>
                        <span>{theta}uV</span>
                    </div>
                    <input
                        type="range" min="0" max="100"
                        value={theta}
                        onChange={(e) => updateParam('theta_amp', parseFloat(e.target.value))}
                        className="accent-green"
                    />
                </div>

                {/* Noise */}
                <div className="pt-4 border-t border-white/5 space-y-1">
                    <div className="flex justify-between text-[10px] mono text-gray-400">
                        <span className="flex items-center gap-1"><Disc size={10} /> NOISE_FLOOR</span>
                        <span>{noise}uV</span>
                    </div>
                    <input
                        type="range" min="0" max="50"
                        value={noise}
                        onChange={(e) => updateParam('noise_amp', parseFloat(e.target.value))}
                    />
                </div>
            </div>
        </div>
    );
};

export default Controls;
