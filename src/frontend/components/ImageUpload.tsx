"use client";

import React from 'react';
import { toast } from "sonner";

interface ImageUploadProps {
    files?: File[];
    setFiles?: React.Dispatch<React.SetStateAction<File[]>>;
    imageUrl: string;
    setImageUrl: (url: string) => void;
    urlLoading: boolean;
    setUrlLoading: (loading: boolean) => void;
    isDragging: boolean;
    setIsDragging: (dragging: boolean) => void;
    disabled?: boolean;
}

export const ImageUpload: React.FC<ImageUploadProps> = ({
    files,
    setFiles,
    imageUrl,
    setImageUrl,
    urlLoading,
    setUrlLoading,
    isDragging,
    setIsDragging,
    disabled = false,
}) => {
    const handleLoadFromUrl = async () => {
        if (!imageUrl.trim()) return;
        setUrlLoading(true);
        try {
            const res = await fetch(imageUrl);
            const blob = await res.blob();
            const fileName = imageUrl.split('/').pop() || 'image.jpg';
            const fetchedFile = new File([blob], fileName, { type: blob.type });
            if (setFiles) {
                setFiles((prev: File[]) => [...(prev || []), fetchedFile]);
            }
            setImageUrl('');
        } catch {
            toast.error('Failed to fetch image from URL');
        } finally {
            setUrlLoading(false);
        }
    };

    const handleFiles = (fileList: FileList | null) => {
        if (!fileList || fileList.length === 0) return;

        if (setFiles) {
            const newFiles = Array.from(fileList).filter(f => f.type.startsWith('image/'));
            setFiles((prev: File[]) => [...(prev || []), ...newFiles]);
        }
        setImageUrl('');
    };

    return (
        <div className="mb-5">
            <span className="flex items-center gap-2 mb-3 text-sm font-medium" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                <span>📜</span> Batch Upload Manuscripts
            </span>

            {/* Drag & Drop / Click Upload Area */}
            <label
                className={`flex flex-col items-center justify-center w-full h-28 rounded-lg transition-all ${isDragging && !disabled ? 'scale-[1.02]' : ''} ${disabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}
                style={{
                    background: isDragging && !disabled ? 'rgba(107, 142, 35, 0.2)' : 'rgba(26, 21, 16, 0.6)',
                    border: isDragging && !disabled ? '2px dashed rgba(107, 142, 35, 0.6)' : '2px dashed rgba(201, 162, 39, 0.4)',
                }}
                onDragOver={(e) => { e.preventDefault(); if (!disabled) setIsDragging(true); }}
                onDragLeave={(e) => { e.preventDefault(); setIsDragging(false); }}
                onDrop={(e) => {
                    e.preventDefault();
                    setIsDragging(false);
                    if (!disabled) handleFiles(e.dataTransfer.files);
                }}
            >
                <div className="flex flex-col items-center justify-center py-4">
                    <span className="text-3xl mb-2" style={{ color: isDragging ? '#6b8e23' : '#8b7355' }}>
                        {isDragging ? '📥' : '📄'}
                    </span>
                    <p className="text-sm text-center px-4" style={{ color: (files?.length) ? '#c9a227' : '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
                        {files && files.length > 0 ? `${files.length} manuscripts selected` : (isDragging ? "Drop manuscripts here..." : "Click or drag images here")}
                    </p>
                </div>
                <input
                    type="file"
                    className="hidden"
                    accept="image/*"
                    multiple={true}
                    disabled={disabled}
                    onChange={(e) => handleFiles(e.target.files)}
                />
            </label>

            {/* URL Input */}
            <div className="mt-3">
                <div className="flex gap-2">
                    <input
                        type="text"
                        value={imageUrl}
                        onChange={(e) => setImageUrl(e.target.value)}
                        disabled={disabled}
                        placeholder="Or paste image URL here..."
                        className="flex-1 px-3 py-2 rounded-lg text-sm focus:outline-none disabled:opacity-50 disabled:cursor-not-allowed"
                        style={{
                            background: 'rgba(26, 21, 16, 0.6)',
                            border: '1px solid rgba(201, 162, 39, 0.3)',
                            color: '#f5f0e6',
                            fontFamily: 'Cormorant Garamond, serif',
                        }}
                    />
                    <button
                        onClick={handleLoadFromUrl}
                        disabled={!imageUrl.trim() || urlLoading || disabled}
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

            {/* File List for Batch Mode */}
            {files && files.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                    {files.map((f) => (
                        <div key={f.name + f.size} className="px-2 py-1 rounded text-xs bg-amber-900/40 text-amber-200 border border-amber-700/50 flex items-center gap-2">
                            {f.name}
                            {!disabled && (
                                <button onClick={(e) => {
                                    e.preventDefault();
                                    if (setFiles) setFiles(files.filter((file) => file !== f));
                                }} className="hover:text-amber-100">×</button>
                            )}
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
};
