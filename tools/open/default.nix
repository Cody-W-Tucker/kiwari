{
  agents,
  rules,
  skills,
  script,
  ...
}:
script {
  name = "open";
  runtimeInputs = [
    agents
    rules
    skills
  ];
  files = [ ./open.sh ];
}
