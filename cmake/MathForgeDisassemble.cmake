execute_process(COMMAND "${TOOL}" -d -C "${MODULE}"
    OUTPUT_FILE "compiler-study.asm" COMMAND_ERROR_IS_FATAL ANY)
file(SHA256 "${MODULE}" module_hash)
file(SHA256 "compiler-study.asm" assembly_hash)
file(WRITE "compiler-study.sha256" "${module_hash}\n${assembly_hash}\n")
