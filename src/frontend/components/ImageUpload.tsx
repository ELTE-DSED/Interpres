"use client";

import React from 'react';

interface ImageUploadProps {
    file: File | null;
    setFile: (file: File | null) => void;
    imageUrl: string;
    setImageUrl: (url: string) => void;
    urlLoading: boolean;
    setUrlLoading: (loading: boolean) => void;
    isDragging: boolean;
    setIsDragging: (dragging: boolean) => void;
}

export const ImageUpload: React.FC<ImageUploadProps> = ({
    file,
    setFile,
    imageUrl,
    setImageUrl,
    urlLoading,
    setUrlLoading,
    isDragging,
    setIsDragging,
}) => {
    const handleLoadFromUrl = async () => {
        if (!imageUrl.trim()) return;
        setUrlLoading(true);
        try {
            const res = await fetch(imageUrl);
            const blob = await res.blob();
            const fileName = imageUrl.split('/').pop() || 'image.jpg';
            const fetchedFile = new File([blob], fileName, { type: blob.type });
            setFile(fetchedFile);
            setImageUrl('');
        } catch {
            alert('Failed to fetch image from URL');
        } finally {
            setUrlLoading(false);
        }
    };

    return (
        <div className="mb-5">
            <label className="flex items-center gap-2 mb-3 text-sm font-medium" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                <span>📜</span> Upload Manuscript
            </label>

            {/* Drag & Drop / Click Upload Area */}
            <label
                className={`flex flex-col items-center justify-center w-full h-28 rounded-lg cursor-pointer transition-all ${isDragging ? 'scale-[1.02]' : ''}`}
                style={{
                    background: isDragging ? 'rgba(107, 142, 35, 0.2)' : 'rgba(26, 21, 16, 0.6)',
                    border: isDragging ? '2px dashed rgba(107, 142, 35, 0.6)' : '2px dashed rgba(201, 162, 39, 0.4)',
                }}
                onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
                onDragLeave={(e) => { e.preventDefault(); setIsDragging(false); }}
                onDrop={(e) => {
                    e.preventDefault();
                    setIsDragging(false);
                    const droppedFile = e.dataTransfer.files?.[0];
                    if (droppedFile && droppedFile.type.startsWith('image/')) {
                        setFile(droppedFile);
                        setImageUrl('');
                    }
                }}
            >
                <div className="flex flex-col items-center justify-center py-4">
                    <span className="text-3xl mb-2" style={{ color: isDragging ? '#6b8e23' : '#8b7355' }}>
                        {isDragging ? '📥' : '📄'}
                    </span>
                    <p className="text-sm text-center px-4" style={{ color: file ? '#c9a227' : '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
                        {file ? file.name : (isDragging ? "Drop thy manuscript here..." : "Click or drag image here")}
                    </p>
                </div>
                <input
                    type="file"
                    className="hidden"
                    accept="image/*"
                    onChange={(e) => { setFile(e.target.files?.[0] || null); setImageUrl(''); }}
                />
            </label>

            {/* URL Input */}
            <div className="mt-3">
                <div className="flex gap-2">
                    <input
                        type="text"
                        value={imageUrl}
                        onChange={(e) => setImageUrl(e.target.value)}
                        placeholder="Or paste image URL here..."
                        className="flex-1 px-3 py-2 rounded-lg text-sm focus:outline-none"
                        style={{
                            background: 'rgba(26, 21, 16, 0.6)',
                            border: '1px solid rgba(201, 162, 39, 0.3)',
                            color: '#f5f0e6',
                            fontFamily: 'Cormorant Garamond, serif',
                        }}
                    />
                    <button
                        onClick={handleLoadFromUrl}
                        disabled={!imageUrl.trim() || urlLoading}
                        className="px-4 py-2 rounded-lg text-sm font-medium transition-all disabled:opacity-50"
                        style={{
                            background: 'rgba(107, 142, 35, 0.3)',
                            border: '1px solid rgba(107, 142, 35, 0.5)',
                            color: '#9bc53d',
                            fontFamily: 'Cinzel, serif',
                        }}
                    >
                        {urlLoading ? '...' : 'Load'}
                    </button>
                </div>
            </div>
        </div>
    );
};
