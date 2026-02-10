import React, { useState } from 'react';
import { Zap, Download, Activity } from 'lucide-react';

const ArtifactPanel = ({ totalChannels = 8, getApiUrl }) => {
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

export default ArtifactPanel;
