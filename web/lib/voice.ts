import { getRelay, sendOffer } from "./api";

export type VoiceCall = { hangUp: () => void };

function iceGathered(connection: RTCPeerConnection): Promise<void> {
  if (connection.iceGatheringState === "complete") return Promise.resolve();
  return new Promise((resolve) => {
    const timer = setTimeout(resolve, 3000);
    connection.addEventListener("icegatheringstatechange", () => {
      if (connection.iceGatheringState === "complete") {
        clearTimeout(timer);
        resolve();
      }
    });
  });
}

/** Connect the microphone to the agent. `onEnd` runs once, when either side hangs up. */
export async function joinCall(
  id: string,
  speaker: HTMLAudioElement,
  onEnd: () => void,
): Promise<VoiceCall> {
  const microphone = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true },
  });
  const connection = new RTCPeerConnection();
  let ping: ReturnType<typeof setInterval> | undefined;
  let ended = false;

  const close = () => {
    clearInterval(ping);
    microphone.getTracks().forEach((track) => track.stop());
    connection.close();
    speaker.srcObject = null;
  };
  const hangUp = () => {
    if (ended) return;
    ended = true;
    close();
    onEnd();
  };

  try {
    connection.setConfiguration({ iceServers: await getRelay(id) });
    connection.addTrack(microphone.getAudioTracks()[0], microphone);
    connection.addEventListener("track", (event) => {
      speaker.srcObject = new MediaStream([event.track]);
      void speaker.play();
    });
    connection.addEventListener("connectionstatechange", () => {
      if (["failed", "closed"].includes(connection.connectionState)) hangUp();
    });

    // The server treats a call as dropped when these pings stop.
    const channel = connection.createDataChannel("chat");
    channel.addEventListener("open", () => {
      ping = setInterval(() => {
        if (channel.readyState === "open") channel.send(`ping: ${Date.now()}`);
      }, 1000);
    });
    channel.addEventListener("close", hangUp);

    await connection.setLocalDescription(await connection.createOffer());
    await iceGathered(connection);
    const answer = await sendOffer(id, connection.localDescription!.sdp);
    await connection.setRemoteDescription({ type: "answer", sdp: answer.sdp });
  } catch (error) {
    ended = true;
    close();
    throw error;
  }
  return { hangUp };
}
