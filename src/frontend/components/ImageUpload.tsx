"use client";

import React from 'react';
import { toast } from "sonner";

interface ImageUploadProps {
    file: File | null;
    setFile: (file: File | null) => void;
    files?: File[] | null;
    setFiles?: React.Dispatch<React.SetStateAction<File[] | null>>;
    multiple?: boolean;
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
    files,
    setFiles,
    multiple = false,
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
            if (multiple && setFiles) {
                setFiles([fetchedFile]);
            } else {
                setFile(fetchedFile);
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

        if (multiple && setFiles) {
            const newFiles = Array.from(fileList).filter(f => f.type.startsWith('image/'));
            setFiles((prev: File[] | null) => [...(prev || []), ...newFiles]);
        } else {
            const picked = fileList[0];
            if (picked && picked.type.startsWith('image/')) {
                setFile(picked);
            }
        }
        setImageUrl('');
    };

    return (
        <div className="mb-5">
            <label className="flex items-center gap-2 mb-3 text-sm font-medium" style={{ fontFamily: 'Cinzel, serif', color: '#c9a227' }}>
                <span>📜</span> {multiple ? "Batch Upload Manuscripts" : "Upload Manuscript"}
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
                    handleFiles(e.dataTransfer.files);
                }}
            >
                <div className="flex flex-col items-center justify-center py-4">
                    <span className="text-3xl mb-2" style={{ color: isDragging ? '#6b8e23' : '#8b7355' }}>
                        {isDragging ? '📥' : '📄'}
                    </span>
                    <p className="text-sm text-center px-4" style={{ color: (multiple ? files?.length : file) ? '#c9a227' : '#8b7355', fontFamily: 'Cormorant Garamond, serif' }}>
                        {multiple
                            ? (files && files.length > 0 ? `${files.length} manuscripts selected` : (isDragging ? "Drop manuscripts here..." : "Click or drag images here"))
                            : (file ? file.name : (isDragging ? "Drop thy manuscript here..." : "Click or drag image here"))
                        }
                    </p>
                </div>
                <input
                    type="file"
                    className="hidden"
                    accept="image/*"
                    multiple={multiple}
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

            {/* File List for Batch Mode */}
            {multiple && files && files.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                    {files.map((f, i) => (
                        <div key={i} className="px-2 py-1 rounded text-xs bg-amber-900/40 text-amber-200 border border-amber-700/50 flex items-center gap-2">
                            {f.name}
                            <button onClick={(e) => {
                                e.preventDefault();
                                if (setFiles) setFiles(files.filter((_, idx) => idx !== i));
                            }} className="hover:text-amber-100">×</button>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
};
