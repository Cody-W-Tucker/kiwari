if [ "$#" -eq 0 ]; then
  echo "Usage: kiwari open LANGUAGE ..." >&2
  exit 2
fi
skills
agents init
rules init "$@"
