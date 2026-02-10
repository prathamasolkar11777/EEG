import React, { useEffect, useRef } from 'react';
import { Activity } from 'lucide-react';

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

export default BandpowerGraph;
