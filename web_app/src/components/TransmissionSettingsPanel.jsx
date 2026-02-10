import React, { useState, useEffect } from 'react';
import { Wifi, Radio, Server, CheckCircle, XCircle } from 'lucide-react';

const TransmissionSettingsPanel = ({ transmission, onUpdate, onTest }) => {
    const [config, setConfig] = useState({
        active: false,
        protocol: 'mqtt',
        status: 'DISCONNECTED',
        mqtt: { host: 'localhost', port: 1883, topic: 'brainvigil/eeg/data' },
        uart: { port: 'COM3', baudrate: 115200 }
    });

    const [testStatus, setTestStatus] = useState(null);

    useEffect(() => {
        if (transmission) {
            setConfig(prev => ({ ...prev, ...transmission }));
        }
    }, [transmission]);

    const updateNested = (category, field, val) => {
        setConfig(prev => ({
            ...prev,
            [category]: { ...prev[category], [field]: val }
        }));
    };

    const handleSave = () => {
        onUpdate && onUpdate(config);
    };

    const handleTest = async () => {
        setTestStatus('Testing...');
        if (onTest) {
            const res = await onTest(config);
            setTestStatus(res.message);
            setTimeout(() => setTestStatus(null), 5000);
        }
    };

    return (
        <div className="bg-slate-800 rounded-xl p-6 shadow-lg border border-slate-700 h-full">
            <div className="flex items-center gap-3 mb-6">
                <div className="p-2 bg-emerald-500/20 rounded-lg text-emerald-400">
                    <Radio size={24} />
                </div>
                <div>
                    <h2 className="text-xl font-bold text-slate-100">Data Transmission</h2>
                    <p className="text-xs text-slate-400">Stream to External Systems</p>
                </div>
            </div>

            <div className="space-y-6">
                {/* Toggle & Status */}
                <div className="bg-slate-900/50 p-4 rounded-xl border border-slate-700 flex items-center justify-between">
                    <div className="flex items-center gap-3">
                        <div className={`w-3 h-3 rounded-full ${config.active ? 'bg-emerald-500 shadow-[0_0_10px_#10b981]' : 'bg-slate-600'}`} />
                        <span className="font-mono text-sm text-slate-300">{config.active ? 'STREAMING' : 'IDLE'}</span>
                    </div>
                    <label className="relative inline-flex items-center cursor-pointer">
                        <input type="checkbox" checked={config.active} onChange={e => setConfig({ ...config, active: e.target.checked })} className="sr-only peer" />
                        <div className="w-11 h-6 bg-slate-700 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-emerald-800 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-emerald-600"></div>
                    </label>
                </div>

                {/* Protocol Select */}
                <div className="grid grid-cols-2 gap-2 bg-slate-900/50 p-1 rounded-lg">
                    <button
                        onClick={() => setConfig({ ...config, protocol: 'mqtt' })}
                        className={`py-2 rounded-md text-sm font-bold flex items-center justify-center gap-2 transition-all ${config.protocol === 'mqtt' ? 'bg-emerald-600 text-white shadow-lg' : 'text-slate-400 hover:text-white'}`}
                    >
                        <Wifi size={16} /> MQTT
                    </button>
                    <button
                        onClick={() => setConfig({ ...config, protocol: 'uart' })}
                        className={`py-2 rounded-md text-sm font-bold flex items-center justify-center gap-2 transition-all ${config.protocol === 'uart' ? 'bg-amber-600 text-white shadow-lg' : 'text-slate-400 hover:text-white'}`}
                    >
                        <Server size={16} /> UART/Serial
                    </button>
                </div>

                {/* Config Fields */}
                <div className="space-y-3 animate-in fade-in slide-in-from-top-2 duration-300">
                    {config.protocol === 'mqtt' ? (
                        <>
                            <div>
                                <label className="block text-[10px] uppercase text-slate-500 mb-1">Broker Host</label>
                                <input type="text" value={config.mqtt.host} onChange={e => updateNested('mqtt', 'host', e.target.value)}
                                    className="w-full bg-slate-900 border border-slate-700 p-2 rounded text-sm text-emerald-300 focus:border-emerald-500 outline-none font-mono" />
                            </div>
                            <div className="grid grid-cols-3 gap-3">
                                <div className="col-span-1">
                                    <label className="block text-[10px] uppercase text-slate-500 mb-1">Port</label>
                                    <input type="number" value={config.mqtt.port} onChange={e => updateNested('mqtt', 'port', parseInt(e.target.value))}
                                        className="w-full bg-slate-900 border border-slate-700 p-2 rounded text-sm text-emerald-300 focus:border-emerald-500 outline-none font-mono" />
                                </div>
                                <div className="col-span-2">
                                    <label className="block text-[10px] uppercase text-slate-500 mb-1">Topic</label>
                                    <input type="text" value={config.mqtt.topic} onChange={e => updateNested('mqtt', 'topic', e.target.value)}
                                        className="w-full bg-slate-900 border border-slate-700 p-2 rounded text-sm text-emerald-300 focus:border-emerald-500 outline-none font-mono" />
                                </div>
                            </div>
                        </>
                    ) : (
                        <>
                            <div>
                                <label className="block text-[10px] uppercase text-slate-500 mb-1">COM Port</label>
                                <input type="text" value={config.uart.port} onChange={e => updateNested('uart', 'port', e.target.value)}
                                    className="w-full bg-slate-900 border border-slate-700 p-2 rounded text-sm text-amber-300 focus:border-amber-500 outline-none font-mono" />
                            </div>
                            <div>
                                <label className="block text-[10px] uppercase text-slate-500 mb-1">Baud Rate</label>
                                <select value={config.uart.baudrate} onChange={e => updateNested('uart', 'baudrate', parseInt(e.target.value))}
                                    className="w-full bg-slate-900 border border-slate-700 p-2 rounded text-sm text-amber-300 focus:border-amber-500 outline-none font-mono">
                                    <option value="9600">9600</option>
                                    <option value="57600">57600</option>
                                    <option value="115200">115200</option>
                                    <option value="230400">230400</option>
                                </select>
                            </div>
                        </>
                    )}
                </div>

                {/* Actions */}
                <div className="flex gap-3 pt-4 border-t border-slate-700">
                    <button onClick={handleTest} className="flex-1 py-2 bg-slate-700 hover:bg-slate-600 rounded-lg text-sm font-semibold text-white transition-colors">
                        Test Connection
                    </button>
                    <button onClick={handleSave} className="flex-1 py-2 bg-emerald-600 hover:bg-emerald-500 rounded-lg text-sm font-semibold text-white transition-colors">
                        Save & Activate
                    </button>
                </div>

                {testStatus && (
                    <div className={`mt-2 p-2 rounded text-xs font-mono text-center flex items-center justify-center gap-2 ${testStatus.includes('Success') ? 'bg-emerald-900/30 text-emerald-400' : 'bg-red-900/30 text-red-400'}`}>
                        {testStatus.includes('Success') ? <CheckCircle size={12} /> : <XCircle size={12} />}
                        {testStatus}
                    </div>
                )}
            </div>
        </div>
    );
};

export default TransmissionSettingsPanel;
