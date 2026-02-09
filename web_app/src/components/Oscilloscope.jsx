
import React, { useRef, useEffect } from 'react';

const Oscilloscope = ({ data, channels = 8, samplingRate = 250 }) => {
    const canvasRef = useRef(null);
    const bufferRef = useRef([]);
    const animationRef = useRef(null);

    // Configuration
    const VISIBLE_SECONDS = 5;
    const BUFFER_SIZE = samplingRate * VISIBLE_SECONDS;

    // Initialize buffer
    useEffect(() => {
        bufferRef.current = Array(channels).fill(0).map(() => Array(BUFFER_SIZE).fill(0));
    }, [channels, samplingRate]);

    // Update buffer with new data
    useEffect(() => {
        if (!data || !data.samples) return;

        const newSamples = data.samples; // Array of [ch1, ch2, ...]

        // Transpose and append
        // samples is list of vectors. We need vector of lists.
        // Actually, data.samples is [[ch1_val, ch2_val, ...], ...]

        const buffer = bufferRef.current;

        newSamples.forEach(sampleVector => {
            sampleVector.forEach((val, chIdx) => {
                if (buffer[chIdx]) {
                    buffer[chIdx].push(val);
                    if (buffer[chIdx].length > BUFFER_SIZE) {
                        buffer[chIdx].shift();
                    }
                }
            });
        });

    }, [data]);

    // Render Loop
    useEffect(() => {
        const canvas = canvasRef.current;
        const ctx = canvas.getContext('2d');

        const render = () => {
            if (!canvas) return;

            const { width, height } = canvas;
            ctx.clearRect(0, 0, width, height);

            // Style
            ctx.lineWidth = 1.5;
            ctx.shadowBlur = 4;

            const channelHeight = height / channels;
            const buffer = bufferRef.current;

            buffer.forEach((channelData, chIdx) => {
                const yOffset = chIdx * channelHeight + channelHeight / 2;

                ctx.beginPath();
                ctx.strokeStyle = `hsl(${chIdx * 360 / channels}, 100%, 70%)`;
                ctx.shadowColor = `hsl(${chIdx * 360 / channels}, 100%, 50%)`;

                // Downsampling for performance if needed
                const step = 1;

                for (let i = 0; i < channelData.length; i += step) {
                    const x = (i / BUFFER_SIZE) * width;
                    // Scale value: assuming range -100 to 100 uV maps to channel height
                    // We need a scale factor.
                    // Let's say +/- 100uV is full height of channel strip (highly sensitive)
                    const scale = channelHeight / 200;
                    const y = yOffset - (channelData[i] * scale);

                    if (i === 0) ctx.moveTo(x, y);
                    else ctx.lineTo(x, y);
                }
                ctx.stroke();
            });

            animationRef.current = requestAnimationFrame(render);
        };

        render();

        return () => cancelAnimationFrame(animationRef.current);
    }, [channels, samplingRate]);

    return (
        <div className="w-full h-full bg-black/40 backdrop-blur-md rounded-xl border border-white/10 p-4 shadow-2xl">
            <h2 className="text-white/80 font-mono text-sm mb-2">TIME SERIES // LIVE FEED</h2>
            <canvas
                ref={canvasRef}
                width={1200}
                height={600}
                className="w-full h-[500px] rounded-lg bg-black/20"
            />
        </div>
    );
};

export default Oscilloscope;
