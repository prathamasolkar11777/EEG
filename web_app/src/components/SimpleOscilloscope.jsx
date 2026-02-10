import React, { useEffect, useRef } from 'react';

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

export default SimpleOscilloscope;
