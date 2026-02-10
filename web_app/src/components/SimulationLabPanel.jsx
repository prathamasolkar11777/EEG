import React, { useState } from 'react';
import { Activity, Brain, Moon, Sun, AlertTriangle } from 'lucide-react';

const SimulationLabPanel = ({ onStateChange, getApiUrl }) => {
    const [activeMode, setActiveMode] = useState('baseline');
    const [lastAction, setLastAction] = useState(null);

    const predefinedStates = [
        { id: 'baseline', name: 'Baseline Awake', icon: Sun, color: 'text-yellow-400', desc: 'Normal alpha/beta rhythm' },
        { id: 'light_sleep', name: 'Light Sleep (N1/N2)', icon: Moon, color: 'text-blue-300', desc: 'Theta waves, spindles' },
        { id: 'deep_sleep', name: 'Deep Sleep (N3)', icon: Moon, color: 'text-indigo-400', desc: 'Slow delta waves' },
        { id: 'anesthesia', name: 'Anesthesia', icon: Activity, color: 'text-purple-400', desc: 'Burst suppression' },
        { id: 'seizure', name: 'Generalized Seizure', icon: AlertTriangle, color: 'text-red-500', desc: 'High-amp 3Hz spikes' }
    ];

    const handleStateSelect = async (stateId) => {
        setActiveMode(stateId);
        try {
            const res = await fetch(getApiUrl('/simulation/start'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ mode: stateId })
            });
            const json = await res.json();

            if (json.status === 'ok') {
                setLastAction(`Activated: ${stateId}`);
                if (onStateChange) onStateChange(json.state);
            } else {
                setLastAction('Error: ' + json.message);
            }
        } catch (e) {
            console.error(e);
            setLastAction('Error activating state');
        }
    };

    const stopSimulation = async () => {
        setActiveMode(null);
        try {
            const res = await fetch(getApiUrl('/simulation/stop'), { method: 'POST' });
            const json = await res.json();

            if (json.status === 'ok') {
                setLastAction('Simulation Stopped');
                if (onStateChange) onStateChange(json.state);
            }
        } catch (e) {
            console.error(e);
        }
    };

    return (
        <div className="bg-slate-800 rounded-xl p-6 shadow-lg border border-slate-700 h-full flex flex-col">
            <div className="flex items-center gap-3 mb-6">
                <div className="p-2 bg-indigo-500/20 rounded-lg text-indigo-400">
                    <Brain size={24} />
                </div>
                <div>
                    <h2 className="text-xl font-bold text-slate-100">Neurological States Lab</h2>
                    <p className="text-xs text-slate-400">Simulate brain conditions</p>
                </div>
            </div>

            <div className="flex-1 space-y-3 overflow-y-auto pr-2">
                {predefinedStates.map(state => {
                    const Icon = state.icon;
                    const isActive = activeMode === state.id;
                    return (
                        <button
                            key={state.id}
                            onClick={() => handleStateSelect(state.id)}
                            className={`w-full text-left p-4 rounded-xl border transition-all duration-200 flex items-center gap-4 ${isActive
                                ? 'bg-indigo-600/20 border-indigo-500 shadow-[0_0_15px_rgba(99,102,241,0.2)]'
                                : 'bg-slate-700/30 border-slate-700 hover:bg-slate-700 hover:border-slate-600'
                                }`}
                        >
                            <div className={`p-3 rounded-full ${isActive ? 'bg-indigo-500/20' : 'bg-slate-800'}`}>
                                <Icon size={20} className={state.color} />
                            </div>
                            <div>
                                <h3 className={`font-bold ${isActive ? 'text-indigo-300' : 'text-slate-200'}`}>{state.name}</h3>
                                <p className="text-xs text-slate-400">{state.desc}</p>
                            </div>
                            {isActive && (
                                <div className="ml-auto">
                                    <span className="flex h-3 w-3 relative">
                                        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-indigo-400 opacity-75"></span>
                                        <span className="relative inline-flex rounded-full h-3 w-3 bg-indigo-500"></span>
                                    </span>
                                </div>
                            )}
                        </button>
                    );
                })}
            </div>

            <div className="mt-6 pt-4 border-t border-slate-700">
                <button
                    onClick={stopSimulation}
                    className="w-full py-3 rounded-xl border border-slate-600 text-slate-400 hover:bg-slate-700 hover:text-white transition-colors text-sm font-semibold uppercase tracking-wider"
                >
                    Reset to Baseline
                </button>
                {lastAction && (
                    <div className="mt-2 text-center text-xs text-slate-500 animate-fade-in">
                        {lastAction}
                    </div>
                )}
            </div>
        </div>
    );
};

export default SimulationLabPanel;
