
import React, { useEffect, useRef } from 'react';

const SpectrumAnalyzer = ({ data }) => {
    const canvasRef = useRef(null);
    const animationRef = useRef(null);

    // Store accumulated samples for FFT window
    const bufferRef = useRef([]);
    const FFT_SIZE = 256; // Power of 2

    // Simple Cooley-Tukey FFT implementation
    const fft = (data) => {
        const n = data.length;
        if (n <= 1) return data;

        const even = fft(data.filter((_, i) => i % 2 === 0));
        const odd = fft(data.filter((_, i) => i % 2 !== 0));

        const combined = new Array(n);
        for (let i = 0; i < n / 2; i++) {
            const t = odd[i] * Math.exp(-2 * Math.PI * i / n); // Simplified, handling complex numbers properly requires more
            // Since we are doing real-time vis and JS complex math is verbose, 
            // let's use a simpler DFT for small size or just magnitude estimation
            // Actually, for vis, a simple DFT over limited bins (0-60Hz) is fast enough
        }
        // Falling back to DFT for simplicity and correctness without external lib
        return dft(data);
    };

    const dft = (signal) => {
        const N = signal.length;
        const spectrum = [];
        // We only care about 0-60Hz. 
        // Fs = 250Hz. Bin width = 250/256 ~= 1Hz.
        // 0-60Hz = first 60 bins.

        for (let k = 0; k < 64; k++) { // Optimization: only calc needed bins
            let re = 0;
            let im = 0;
            for (let n = 0; n < N; n++) {
                const theta = (2 * Math.PI * k * n) / N;
                re += signal[n] * Math.cos(theta);
                im -= signal[n] * Math.sin(theta);
            }
            const magnitude = Math.sqrt(re * re + im * im) / N;
            spectrum.push(magnitude);
        }
        return spectrum;
    }

    useEffect(() => {
        if (!data || !data.samples) return;

        // Flatten chunks and append to buffer (taking Ch1)
        data.samples.forEach(sample => {
            if (sample.length > 0) {
                bufferRef.current.push(sample[0]); // Analyze Ch1
            }
        });

        // Keep buffer size limit
        if (bufferRef.current.length > FFT_SIZE) {
            bufferRef.current = bufferRef.current.slice(-FFT_SIZE);
        }

    }, [data]);

    useEffect(() => {
        const canvas = canvasRef.current;
        const ctx = canvas.getContext('2d');

        const render = () => {
            const { width, height } = canvas;
            ctx.clearRect(0, 0, width, height);

            const buffer = bufferRef.current;
            if (buffer.length < FFT_SIZE) {
                animationRef.current = requestAnimationFrame(render);
                return;
            }

            // Perform Analysis
            // Apply Hanning Window
            const windowed = buffer.map((val, i) => val * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / FFT_SIZE)));
            const spectrum = dft(windowed);

            const barWidth = width / spectrum.length;

            // Draw Bars
            spectrum.shift(); // Remove DC
            spectrum.forEach((mag, i) => {
                // Log scale for magnitude roughly
                const h = Math.min(height, mag * 2000); // Scale factor needs tuning

                const x = i * barWidth;
                const y = height - h;

                const gradient = ctx.createLinearGradient(0, height, 0, y);
                gradient.addColorStop(0, 'rgba(100, 50, 255, 0.2)');
                gradient.addColorStop(1, 'rgba(0, 243, 255, 0.9)');

                ctx.fillStyle = gradient;
                ctx.fillRect(x, y, barWidth - 1, h);
            });

            animationRef.current = requestAnimationFrame(render);
        };

        render();

        return () => cancelAnimationFrame(animationRef.current);
    }, []);

    return (
        <div className="w-full h-full relative">
            <div className="absolute top-2 left-2 text-xs mono text-cyan-400 mix-blend-screen z-10">REAL-TIME DFT (CH1)</div>
            <canvas ref={canvasRef} width={800} height={150} className="w-full h-full" />
        </div>
    );
};

export default SpectrumAnalyzer;
