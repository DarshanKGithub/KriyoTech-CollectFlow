"use client";

import {
  useState,
  useCallback,
  useEffect,
  useRef,
  useImperativeHandle,
} from "react";
import { usePWA } from "./PWAProvider";
import { useOfflineQueue } from "@/lib/offline-api";
import {
  UiButton,
  UiBox,
  UiH1,
  UiText,
  UiInput,
  UiLabel,
  UiSection,
  UiAlert,
  UiMain,
  UiTextarea,
} from "@/components/product-ui";
import {
  Camera,
  Truck,
  Package,
  CheckCircle,
  AlertCircle,
  WifiOff,
  Wifi,
  RefreshCw,
} from "lucide-react";

interface PODData {
  tripId: string;
  deliveryId: string;
  signature?: string;
  photo?: string;
  notes?: string;
  timestamp: string;
  latitude?: number;
  longitude?: number;
}

export function DriverPWAApp() {
  const { isOnline, isInstallable, installApp } = usePWA();
  const {
    queueRequest,
    pendingCount,
    isOnline: queueOnline,
  } = useOfflineQueue();
  const [pods, setPods] = useState<PODData[]>([]);
  const [currentPod, setCurrentPod] = useState<Partial<PODData>>({});
  const [showCamera, setShowCamera] = useState(false);
  const [cameraStream, setCameraStream] = useState<MediaStream | null>(null);
  const [capturedPhoto, setCapturedPhoto] = useState<string | null>(null);
  const [signature, setSignature] = useState<string | null>(null);
  const signatureCanvas = useRef<HTMLCanvasElement | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Load saved PODs from IndexedDB
  useEffect(() => {
    loadPODs();
  }, []);

  const loadPODs = async () => {
    // Load from localStorage for demo
    const saved = localStorage.getItem("driver-pods");
    if (saved) {
      setPods(JSON.parse(saved));
    }
  };

  const savePOD = async (pod: PODData) => {
    const updated = [...pods, pod];
    setPods(updated);
    localStorage.setItem("driver-pods", JSON.stringify(updated));
  };

  const handleSignatureStart = (canvas: HTMLCanvasElement) => {
    signatureCanvas.current = canvas;
  };

  const handleSignatureEnd = () => {
    if (signatureCanvas.current) {
      const dataUrl = signatureCanvas.current.toDataURL("image/png");
      setSignature(dataUrl);
    }
  };

  const clearSignature = () => {
    if (signatureCanvas.current) {
      const ctx = signatureCanvas.current.getContext("2d");
      if (ctx)
        ctx.clearRect(
          0,
          0,
          signatureCanvas.current.width,
          signatureCanvas.current.height,
        );
    }
    setSignature(null);
  };

  const startCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
      });
      setCameraStream(stream);
      setShowCamera(true);
    } catch (error) {
      console.error("Camera access denied:", error);
      alert("Camera access is required for photo capture");
    }
  };

  const stopCamera = () => {
    if (cameraStream) {
      cameraStream.getTracks().forEach((track) => track.stop());
      setCameraStream(null);
      setShowCamera(false);
    }
  };

  const capturePhoto = () => {
    if (!cameraStream || !signatureCanvas) return;
    const video = document.createElement("video");
    video.srcObject = cameraStream;
    video.play();
    video.onloadeddata = () => {
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const ctx = canvas.getContext("2d");
      if (ctx) {
        ctx.drawImage(video, 0, 0);
        const dataUrl = canvas.toDataURL("image/jpeg", 0.8);
        setCapturedPhoto(dataUrl);
      }
      stopCamera();
    };
  };

  const submitPOD = async () => {
    if (!currentPod.tripId || !currentPod.deliveryId) {
      alert("Please fill in Trip ID and Delivery ID");
      return;
    }

    setIsSubmitting(true);
    const pod: PODData = {
      ...currentPod,
      signature: signature || undefined,
      photo: capturedPhoto || undefined,
      timestamp: new Date().toISOString(),
    } as PODData;

    try {
      await queueRequest("/api/v1/pod", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(pod),
      });

      await savePOD(pod);
      setCurrentPod({});
      setCapturedPhoto(null);
      setSignature(null);
      if (signatureCanvas.current) {
        const ctx = signatureCanvas.current.getContext("2d");
        if (ctx)
          ctx.clearRect(
            0,
            0,
            signatureCanvas.current.width,
            signatureCanvas.current.height,
          );
      }
      alert("POD submitted successfully!");
    } catch (error) {
      console.error("Failed to submit POD:", error);
      // Queue for later
      await savePOD(pod);
      alert("Saved offline. Will sync when online.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const getLocation = () => {
    if (!navigator.geolocation) {
      alert("Geolocation not supported");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setCurrentPod((prev) => ({
          ...prev,
          latitude: pos.coords.latitude,
          longitude: pos.coords.longitude,
        }));
      },
      (err) => console.error("Geolocation error:", err),
      { enableHighAccuracy: true, timeout: 10000 },
    );
  };

  return (
    <UiMain className="min-h-screen bg-[#F5F7F5] p-4">
      {/* Online/Offline Status */}
      <UiBox className="mb-4 flex items-center justify-between">
        <UiBox className="flex items-center gap-2">
          {isOnline ? (
            <Wifi className="h-5 w-5 text-emerald-600" />
          ) : (
            <WifiOff className="h-5 w-5 text-rose-600" />
          )}
          <UiText className={isOnline ? "text-emerald-600" : "text-rose-600"}>
            {isOnline ? "Online" : "Offline"}
          </UiText>
          {pendingCount > 0 && (
            <UiBox className="flex items-center gap-1 bg-amber-100 text-amber-800 px-2 py-1 rounded">
              <RefreshCw className="h-4 w-4 animate-spin" />
              <UiText className="text-xs">{pendingCount} pending</UiText>
            </UiBox>
          )}
        </UiBox>
        {isInstallable && (
          <UiButton
            onClick={installApp}
            className="bg-forest text-white px-3 py-2 text-sm"
          >
            Install App
          </UiButton>
        )}
      </UiBox>

      {/* Current POD Form */}
      <UiSection className="mb-4">
        <UiH1 className="text-xl font-bold">Proof of Delivery</UiH1>
        <UiBox className="mt-4 space-y-4">
          <UiLabel className="block">
            <UiText className="text-xs font-semibold">Trip ID</UiText>
            <UiInput
              value={currentPod.tripId || ""}
              onChange={(e) =>
                setCurrentPod((prev) => ({ ...prev, tripId: e.target.value }))
              }
              placeholder="TRIP-12345"
              className="mt-1"
            />
          </UiLabel>

          <UiLabel className="block">
            <UiText className="text-xs font-semibold">Delivery ID</UiText>
            <UiInput
              value={currentPod.deliveryId || ""}
              onChange={(e) =>
                setCurrentPod((prev) => ({
                  ...prev,
                  deliveryId: e.target.value,
                }))
              }
              placeholder="DEL-67890"
              className="mt-1"
            />
          </UiLabel>

          <UiLabel className="block">
            <UiText className="text-xs font-semibold">Notes</UiText>
            <UiTextarea
              value={currentPod.notes || ""}
              onChange={(e) =>
                setCurrentPod((prev) => ({ ...prev, notes: e.target.value }))
              }
              placeholder="Delivery notes..."
              className="mt-1"
              rows={2}
            />
          </UiLabel>

          <UiButton onClick={getLocation} className="w-full border border-line">
            <Truck className="h-4 w-4 mr-2" />
            Capture Location
          </UiButton>

          {/* Signature Pad */}
          <UiBox className="border border-line rounded-lg p-4">
            <UiText className="text-sm font-medium mb-2">
              Recipient Signature
            </UiText>
            {signature ? (
              <UiBox className="relative">
                <img
                  src={signature}
                  alt="Signature"
                  className="max-w-full h-auto border border-line rounded"
                />
                <UiButton
                  onClick={clearSignature}
                  className="absolute top-2 right-2 text-rose-600 border-rose-600 border"
                >
                  <AlertCircle className="h-4 w-4" />
                </UiButton>
              </UiBox>
            ) : (
              <UiBox className="border-2 border-dashed border-line rounded-lg h-32 flex items-center justify-center">
                <SignaturePad
                  onStart={handleSignatureStart}
                  onEnd={handleSignatureEnd}
                  canvasRef={signatureCanvas}
                />
              </UiBox>
            )}
          </UiBox>

          {/* Photo Capture */}
          <UiBox className="border border-line rounded-lg p-4">
            <UiText className="text-sm font-medium mb-2">Delivery Photo</UiText>
            {capturedPhoto ? (
              <UiBox className="relative">
                <img
                  src={capturedPhoto}
                  alt="Delivery photo"
                  className="max-w-full h-auto border border-line rounded"
                />
                <UiButton
                  onClick={() => setCapturedPhoto(null)}
                  className="absolute top-2 right-2 text-rose-600 border-rose-600 border text-xs"
                >
                  <AlertCircle className="h-4 w-4" />
                </UiButton>
              </UiBox>
            ) : (
              <UiButton
                onClick={startCamera}
                className="w-full border border-line"
              >
                <Camera className="h-4 w-4 mr-2" />
                Capture Photo
              </UiButton>
            )}
          </UiBox>

          <UiButton
            onClick={submitPOD}
            disabled={
              isSubmitting || !currentPod.tripId || !currentPod.deliveryId
            }
            className="w-full bg-forest text-white py-3"
          >
            {isSubmitting ? "Submitting..." : "Submit POD"}
          </UiButton>
        </UiBox>
      </UiSection>

      {/* Pending PODs */}
      {pods.length > 0 && (
        <UiSection>
          <UiH1 className="text-xl font-bold mb-4">
            Submitted PODs ({pods.length})
          </UiH1>
          <UiBox className="space-y-2">
            {pods
              .slice(-5)
              .reverse()
              .map((pod) => (
                <UiBox
                  key={pod.timestamp}
                  className="border border-line rounded-lg p-3 bg-white"
                >
                  <UiBox className="flex items-center justify-between">
                    <UiBox>
                      <UiText className="font-medium">
                        {pod.tripId} / {pod.deliveryId}
                      </UiText>
                      <UiText className="text-xs text-slate-500">
                        {new Date(pod.timestamp).toLocaleString()}
                      </UiText>
                    </UiBox>
                    <UiBox className="flex items-center gap-2">
                      {pod.signature && (
                        <CheckCircle className="h-4 w-4 text-emerald-600" />
                      )}
                      {pod.photo && (
                        <Package className="h-4 w-4 text-emerald-600" />
                      )}
                      {pod.latitude && (
                        <Truck className="h-4 w-4 text-emerald-600" />
                      )}
                    </UiBox>
                  </UiBox>
                </UiBox>
              ))}
          </UiBox>
        </UiSection>
      )}
    </UiMain>
  );
}

// Simple signature pad component
function SignaturePad({
  onStart,
  onEnd,
  canvasRef,
}: {
  onStart: (canvas: HTMLCanvasElement) => void;
  onEnd: () => void;
  canvasRef: React.Ref<HTMLCanvasElement>;
}) {
  const [isDrawing, setIsDrawing] = useState(false);
  const canvasRefInternal = useRef<HTMLCanvasElement>(null);

  useImperativeHandle(canvasRef, () => canvasRefInternal.current!);

  const handleMouseDown = (e: React.MouseEvent | React.TouchEvent) => {
    setIsDrawing(true);
    const canvas = canvasRefInternal.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    onStart(canvas);
    const rect = canvas.getBoundingClientRect();
    const x = ("touches" in e ? e.touches[0].clientX : e.clientX) - rect.left;
    const y = ("touches" in e ? e.touches[0].clientY : e.clientY) - rect.top;
    ctx.beginPath();
    ctx.moveTo(x, y);
  };

  const handleMouseMove = (e: React.MouseEvent | React.TouchEvent) => {
    if (!isDrawing) return;
    const canvas = canvasRefInternal.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const rect = canvas.getBoundingClientRect();
    const x = ("touches" in e ? e.touches[0].clientX : e.clientX) - rect.left;
    const y = ("touches" in e ? e.touches[0].clientY : e.clientY) - rect.top;
    ctx.lineTo(x, y);
    ctx.strokeStyle = "#1F3D2B";
    ctx.lineWidth = 2;
    ctx.lineCap = "round";
    ctx.stroke();
  };

  const handleMouseUp = () => {
    setIsDrawing(false);
    onEnd();
  };

  return (
    <canvas
      ref={canvasRefInternal}
      className="w-full h-full touch-none"
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
      onTouchStart={handleMouseDown}
      onTouchMove={handleMouseMove}
      onTouchEnd={handleMouseUp}
      style={{ width: "100%", height: "100%" }}
    />
  );
}
