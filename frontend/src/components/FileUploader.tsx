import React, { useRef, useState } from "react";
import { FileCheck2, UploadCloud } from "lucide-react";

interface FileUploaderProps {
  label?: string;
  accept?: string;
  onFileSelect: (file: File) => void;
  selectedFile: File | null;
}

export function FileUploader({
  label = "Upload document (PDF, PNG, JPG — max 15 MB)",
  accept = ".pdf,.png,.jpg,.jpeg,.doc,.docx",
  onFileSelect,
  selectedFile,
}: FileUploaderProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (files: FileList | null) => {
    if (files && files[0]) onFileSelect(files[0]);
  };

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        handleFiles(e.dataTransfer.files);
      }}
      onClick={() => inputRef.current?.click()}
      className={`cursor-pointer rounded-xl border-2 border-dashed p-5 text-center transition ${
        dragging
          ? "border-omni-blue bg-blue-50"
          : selectedFile
          ? "border-emerald-300 bg-emerald-50/50"
          : "border-slate-300 bg-slate-50 hover:border-omni-blue hover:bg-blue-50/30"
      }`}
    >
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => handleFiles(e.target.files)}
      />
      {selectedFile ? (
        <div className="flex items-center justify-center gap-2 text-sm font-medium text-emerald-800">
          <FileCheck2 className="h-5 w-5 text-emerald-600" />
          <span className="truncate">{selectedFile.name}</span>
          <span className="text-xs text-emerald-600">
            ({(selectedFile.size / 1024).toFixed(1)} KB)
          </span>
        </div>
      ) : (
        <div className="flex flex-col items-center gap-1.5 text-slate-600">
          <UploadCloud className="h-6 w-6 text-omni-blue" />
          <p className="text-xs font-semibold">{label}</p>
          <p className="text-[11px] text-slate-400">Drag and drop or click to browse</p>
        </div>
      )}
    </div>
  );
}
