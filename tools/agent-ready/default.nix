{
  nodejs,
  script,
}:
script {
  name = "agent-ready";
  runtimeInputs = [ nodejs ];
  env.KIWARI_AGENT_READY = ./agent-ready.mjs;
  files = [ ./agent-ready.sh ];
}
