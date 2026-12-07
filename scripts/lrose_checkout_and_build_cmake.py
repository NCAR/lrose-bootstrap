#!/usr/bin/env python3

#===========================================================================
#
# Checkout and build LROSE, using cmake.
#
# This script performs the following steps:
#
#   1. clone lrose-core from git, and remove deprecated/
#   2. run cmake with the preset for the package
#   3. perform the build and install
#   4. check the install against the package checklists
#
# The package selects the lrose-core CMake preset:
#   lrose-core -> default
#   samurai    -> samurai
#
# This needs an lrose-core version with CMakePresets.json, and
# CMake 3.21 or later.
#
# You can optionally specify a release date.
#
# Use --help to see the command line options.
#
#===========================================================================

from __future__ import print_function
import os
import sys
import shutil
import subprocess
from optparse import OptionParser
import time
from datetime import datetime
from datetime import date
from datetime import timedelta
import glob
from sys import platform

def main():

    # globals

    global thisScriptName
    thisScriptName = os.path.basename(__file__)

    global thisScriptDir
    thisScriptDir = os.path.dirname(os.path.abspath(__file__))

    global options
    global package

    global releaseName
    global releaseTag
    global releaseDate

    global netcdfDir
    global displaysDir

    global coreDir
    global codebaseDir
    global runtimeLibRelDir

    global prefixDir
    global prefixBinDir
    global prefixLibDir
    global prefixIncludeDir
    global prefixShareDir

    global dateStr
    global logPath
    global logFp

    # parse the command line

    usage = "usage: " + thisScriptName + " [options]"
    homeDir = os.environ['HOME']
    prefixDirDefault = os.path.join(homeDir, 'lrose')
    buildDirDefault = '/tmp/lrose-build'
    logDirDefault = '/tmp/lrose-build/logs'
    parser = OptionParser(usage)
    parser.add_option('--clean',
                      dest='clean', default=False,
                      action="store_true",
                      help='Cleanup tmp build dir')
    parser.add_option('--debug',
                      dest='debug', default=True,
                      action="store_true",
                      help='Set debugging on')
    parser.add_option('--verbose',
                      dest='verbose', default=False,
                      action="store_true",
                      help='Set verbose debugging on')
    parser.add_option('--package',
                      dest='package', default='lrose-core',
                      help='Package name. Options are: ' + \
                      'lrose-core (default), samurai')
    parser.add_option('--releaseDate',
                      dest='releaseDate', default='latest',
                      help='Date from which to compute tag for git clone. Applies if --tag is not used.')
    parser.add_option('--tag',
                      dest='tag', default='master',
                      help='Tag to check out lrose. Overrides --releaseDate')
    parser.add_option('--prefix',
                      dest='prefix', default=prefixDirDefault,
                      help='Install directory, default: ' + prefixDirDefault)
    parser.add_option('--buildDir',
                      dest='buildDir', default=buildDirDefault,
                      help='Temporary build dir, default: ' + buildDirDefault)
    parser.add_option('--buildType',
                      dest='buildType', default='Release',
                      help='Build type. Valid options are Debug, Release (the default), RelWithDebInfo, MinSizeRel. These are passed on to cmake via the CMAKE_BUILD_TYPE variable.')
    parser.add_option('--logDir',
                      dest='logDir', default=logDirDefault,
                      help='Logging dir, default: ' + logDirDefault)
    parser.add_option('--installAllRuntimeLibs',
                      dest='installAllRuntimeLibs', default=False,
                      action="store_true",
                      help=\
                      'Install dynamic runtime libraries for all binaries, ' + \
                      'in a directory relative to the bin dir. ' + \
                      'System libraries are included.')
    parser.add_option('--installLroseRuntimeLibs',
                      dest='installLroseRuntimeLibs', default=False,
                      action="store_true",
                      help=\
                      'Install dynamic runtime lrose libraries for all binaries, ' + \
                      'in a directory relative to the bin dir. ' + \
                      'System libraries are not included.')
    parser.add_option('--buildNetcdf',
                      dest='buildNetcdf', default=False,
                      action="store_true",
                      help='Build netcdf and hdf5 from source')
    parser.add_option('--netcdfPrefix',
                      dest='netcdfPrefix', default=prefixDirDefault,
                      help='Netcdf install directory, default: ' + prefixDirDefault)
    # parser.add_option('--noRpath',
    #                   dest='noRpath', default=False,
    #                   action="store_true",
    #                   help='Do not set a run path at link time - use this for building rpm packages.')
    parser.add_option('--verboseMake',
                      dest='verboseMake', default=False,
                      action="store_true",
                      help='Verbose output for make, default is summary')
    
    (options, args) = parser.parse_args()
    
    if (options.verbose):
        options.debug = True

    # check package name

    # the package selects the lrose-core CMake preset

    global cmakePreset
    presets = { "lrose-core": "default", "samurai": "samurai" }
    if (options.package not in presets):
        print("ERROR: invalid package name: %s:" % options.package, file=sys.stderr)
        print("  options: lrose-core, samurai", file=sys.stderr)
        sys.exit(1)
    cmakePreset = presets[options.package]

    getOSType()

    package = options.package
    runtimeLibRelDir = package + "_runtime_libs"

    # runtime

    now = time.gmtime()
    nowTime = datetime(now.tm_year, now.tm_mon, now.tm_mday,
                       now.tm_hour, now.tm_min, now.tm_sec)
    dateStr = nowTime.strftime("%Y%m%d")

    # set release tag

    if (options.tag != "master"):
        releaseTag = options.tag
        releaseName = options.tag
        releaseDate = "not-set"
    elif (options.releaseDate == "latest"):
        releaseDate = datetime(int(dateStr[0:4]),
                               int(dateStr[4:6]),
                               int(dateStr[6:8]))
        releaseTag = "master"
        releaseName = options.package + "-" + dateStr
    else:
        # check we have a good release date
        releaseDate = datetime(int(options.releaseDate[0:4]),
                               int(options.releaseDate[4:6]),
                               int(options.releaseDate[6:8]))
        releaseTag = options.package + "-" + options.releaseDate[0:8]
        releaseName = releaseTag

    # set directories
    
    coreDir = os.path.join(options.buildDir, "lrose-core")
    displaysDir = os.path.join(options.buildDir, "lrose-displays")
    netcdfDir = os.path.join(options.buildDir, "lrose-netcdf")
    codebaseDir = os.path.join(coreDir, "codebase")

    prefixDir = options.prefix
    prefixBinDir = os.path.join(prefixDir, 'bin')
    prefixLibDir = os.path.join(prefixDir, 'lib')
    prefixIncludeDir = os.path.join(prefixDir, 'include')
    prefixShareDir = os.path.join(prefixDir, 'share')

    # debug print

    if (options.debug):
        print("Running %s:" % thisScriptName, file=sys.stderr)
        print("  osId: ", osId, file=sys.stderr)
        print("  osVersion: ", osVersion, file=sys.stderr)
        print("  package: ", package, file=sys.stderr)
        print("  releaseDate: ", releaseDate, file=sys.stderr)
        print("  releaseName: ", releaseName, file=sys.stderr)
        print("  releaseTag: ", releaseTag, file=sys.stderr)
        print("  cmakePreset: ", cmakePreset, file=sys.stderr)
        print("  buildDir: ", options.buildDir, file=sys.stderr)
        print("  logDir: ", options.logDir, file=sys.stderr)
        print("  coreDir: ", coreDir, file=sys.stderr)
        print("  codebaseDir: ", codebaseDir, file=sys.stderr)
        print("  displaysDir: ", displaysDir, file=sys.stderr)
        print("  netcdfDir: ", netcdfDir, file=sys.stderr)
        print("  prefixDir: ", prefixDir, file=sys.stderr)
        print("  prefixBinDir: ", prefixBinDir, file=sys.stderr)
        print("  prefixLibDir: ", prefixLibDir, file=sys.stderr)
        print("  prefixIncludeDir: ", prefixIncludeDir, file=sys.stderr)
        print("  prefixShareDir: ", prefixShareDir, file=sys.stderr)
        print("  buildNetcdf: ", options.buildNetcdf, file=sys.stderr)
        print("  verboseMake: ", options.verboseMake, file=sys.stderr)
        
    # create build dir
    
    createBuildDir()

    # initialize logging

    if (os.path.isdir(options.logDir) == False):
        os.makedirs(options.logDir, exist_ok=True)
    logPath = os.path.join(options.logDir, "initialize");
    logFp = open(logPath, "w+")
    
    # make dirs

    try:
        os.makedirs(prefixDir, exist_ok=True)
        os.makedirs(prefixBinDir, exist_ok=True)
        os.makedirs(prefixLibDir, exist_ok=True)
        os.makedirs(prefixIncludeDir, exist_ok=True)
        os.makedirs(options.logDir, exist_ok=True)
    except:
        print("  note - dirs already exist", file=sys.stderr)

    # get repos from git

    logPath = prepareLogFile("git-checkout");
    gitCheckout()

    # check this lrose-core version uses CMake presets

    if (not os.path.exists(os.path.join(coreDir, "CMakePresets.json"))):
        print("ERROR: lrose-core has no CMakePresets.json", file=sys.stderr)
        print("  This script needs an lrose-core version with CMake presets.",
              file=sys.stderr)
        print("  For older versions, use lrose-bootstrap at tag pre-cmake-only.",
              file=sys.stderr)
        sys.exit(1)

    # remove code that is not built

    shutil.rmtree(os.path.join(coreDir, "deprecated"), ignore_errors=True)

    # create the release information file
    
    createReleaseInfoFile()

    # prune any empty directories

    prune(codebaseDir)

    # build netcdf support
    
    if (options.buildNetcdf):
        logPath = prepareLogFile("build-netcdf");
        buildNetcdf()

    # build the package

    buildPackage()

    # detect which dynamic libs are needed
    # copy the dynamic libraries into a directory relative
    # to the binary install dir:
    #     bin/${package}_runtime_libs

    if (options.installAllRuntimeLibs):
        scriptPath = os.path.join(thisScriptDir, "installOriginLibFiles.py")
        cmd = scriptPath + \
              " --binDir " + prefixBinDir + \
              " --relDir " + runtimeLibRelDir
        if (options.verbose):
            cmd = cmd + " --verbose"
        elif (options.debug):
            cmd = cmd + " --debug"
        shellCmd(cmd)
    elif (options.installLroseRuntimeLibs):
        scriptPath = os.path.join(thisScriptDir, "installOriginLroseLibs.py")
        cmd = scriptPath + \
              " --binDir " + prefixBinDir + \
              " --libDir " + prefixLibDir + \
              " --relDir " + runtimeLibRelDir
        if (options.verbose):
            cmd = cmd + " --verbose"
        elif (options.debug):
            cmd = cmd + " --debug"
        shellCmd(cmd)

    # perform the install

    logPath = prepareLogFile("do-share-install");
    doShareInstall();

    # check the install

    logPath = prepareLogFile("no-logging");
    checkInstall()

    # delete the tmp dir

    if (options.clean):
        shutil.rmtree(options.buildDir)

    logFp.close()
    sys.exit(0)

########################################################################
# create the build dir

def createBuildDir():

    # check if exists already

    if (os.path.isdir(options.buildDir)):

        print("WARNING: you are about to remove all contents in dir: " + 
              options.buildDir)
        print("===============================================")
        contents = os.listdir(options.buildDir)
        for filename in contents:
            print(("  " + filename))
        print("===============================================")
        answer = "n"
        if (sys.version_info > (3, 0)):
            answer = input("WARNING: do you wish to proceed (y/n)? ")
        else:
            answer = raw_input("WARNING: do you wish to proceed (y/n)? ")
        if (answer != "y"):
            print("  aborting ....")
            sys.exit(1)
                
        # remove it

        shutil.rmtree(options.buildDir)

    # make it clean
    
    print(("INFO: you are about to create build dir: " + 
          options.buildDir))
    
    os.makedirs(options.buildDir, exist_ok=True)

########################################################################
# check out repos from git

def gitCheckout():

    os.chdir(options.buildDir)

    # lrose core

    shellCmd("/bin/rm -rf lrose-core")
    if (options.tag == "master"):
        shellCmd("git clone https://github.com/NCAR/lrose-core")
    else:
        shellCmd("git clone --branch " + releaseTag + \
                 " https://github.com/NCAR/lrose-core")

    # netcdf and hdf5

    if (options.buildNetcdf):
        shellCmd("/bin/rm -rf lrose-netcdf")
        shellCmd("git clone https://github.com/NCAR/lrose-netcdf")

    # color scales and maps in displays repo

    if (options.package != "samurai") :
        shellCmd("/bin/rm -rf lrose-displays")
        shellCmd("git clone https://github.com/NCAR/lrose-displays")

########################################################################
# write release information file

def createReleaseInfoFile():

    # go to core dir

    os.chdir(prefixDir)

    # open info file

    releaseInfoPath = os.path.join(coreDir, "ReleaseInfo.txt")
    info = open(releaseInfoPath, 'w')

    # write release info

    info.write("package:" + package + "\n")
    info.write("version:" + dateStr + "\n")
    info.write("release:" + releaseName + "\n")

    # close

    info.close()

########################################################################
# build netCDF

def buildNetcdf():

    os.chdir(netcdfDir)

    if sys.platform == "darwin":
        shellCmd("./build_and_install_netcdf.osx -x " + prefixDir)
    else:
        shellCmd("./build_and_install_netcdf -x " + prefixDir)

    if sys.platform == "darwin":
        shellCmd("./build_and_install_netcdf.osx -x " + options.netcdfPrefix)
    else:
        shellCmd("./build_and_install_netcdf -x " + options.netcdfPrefix)

########################################################################
# build package

def buildPackage():

    global logPath

    # set the environment

    if (options.installAllRuntimeLibs or options.installLroseRuntimeLibs):
        os.environ["LDFLAGS"] = "-L" + prefixLibDir + " " + \
            "-Wl,--enable-new-dtags," + \
            "-rpath," + \
            "'$$ORIGIN/" + runtimeLibRelDir + \
            ":$$ORIGIN/../lib" + \
            ":" + prefixLibDir + \
            ":" + prefixLibDir + "'"
    #else:
    #    if (not options.noRpath):
    #        os.environ["LDFLAGS"] = "-L" + prefixLibDir + " " + \
    #            "-Wl,--enable-new-dtags," + \
    #            "-rpath," + \
    #            "'" + prefixLibDir + "'"

    if (sys.platform == "darwin"):
        os.environ["PKG_CONFIG_PATH"] = "/usr/local/opt/qt/lib/pkgconfig"

    # print out environment

    logPath = prepareLogFile("print-environment");
    cmd = "env"
    shellCmd(cmd)

    # configure with the package preset, out of source

    logPath = prepareLogFile("run-cmake");
    cmakeBuildDir = os.path.join(coreDir, "_build", cmakePreset)
    os.chdir(coreDir)

    cmd = "cmake -S . -B " + cmakeBuildDir
    cmd = cmd + " --preset " + cmakePreset
    cmd = cmd + " -DCMAKE_INSTALL_PREFIX=" + prefixDir
    cmd = cmd + " -DCMAKE_BUILD_TYPE=" + options.buildType
    shellCmd(cmd)
    
    # perform the build

    logPath = prepareLogFile("do-build");
    cmd = "cmake --build " + cmakeBuildDir + " -j 8"
    if (options.verboseMake):
        cmd = cmd + " --verbose"
    shellCmd(cmd)

    # install

    logPath = prepareLogFile("do-install");
    cmd = "cmake --install " + cmakeBuildDir + " --strip"
    shellCmd(cmd)

########################################################################
# perform share install

def doShareInstall():

    # install docs etc<
    
    os.chdir(coreDir)

    shellCmd("rsync -av LICENSE.txt " + prefixDir)
    shellCmd("rsync -av release_notes " + prefixDir)
    shellCmd("rsync -av docs " + prefixDir)

    # install color scales

    if (os.path.isdir(displaysDir)):
        os.chdir(displaysDir)
        shellCmd("rsync -av color_scales " + prefixShareDir)

########################################################################
# check the install

def checkInstall():

    os.chdir(thisScriptDir)
    print(("============= Checking libs for " + package + " ============="))
    shellCmd("./checkLibs.py" + \
             " --prefix " + prefixDir + \
             " --package " + package)
    print("====================================================")

    print(("============= Checking apps for " + package + " ============="))
    shellCmd("./checkApps.py" + \
             " --prefix " + prefixDir + \
             " --package " + package)
    print("====================================================")
    
    print("**************************************************")
    print("*** Done building auto release *******************")
    print(("*** Installed in dir: " + prefixDir + " ***"))
    print("**************************************************")

########################################################################
# prune empty dirs

def prune(tree):

    # walk the tree
    if (os.path.isdir(tree)):
        contents = os.listdir(tree)

        if (len(contents) == 0):
            if (options.verbose):
                print("pruning empty dir: " + tree, file=logFp)
            shutil.rmtree(tree)
        else:
            for l in contents:
                # remove CVS directories
                if (l == "CVS") or (l == ".git"): 
                    thepath = os.path.join(tree,l)
                    if (options.verbose):
                        print("pruning dir: " + thepath, file=logFp)
                    shutil.rmtree(thepath)
                else:
                    thepath = os.path.join(tree,l)
                    if (os.path.isdir(thepath)):
                        prune(thepath)
            # check if this tree is now empty
            newcontents = os.listdir(tree)
            if (len(newcontents) == 0):
                if (options.verbose):
                    print("pruning empty dir: " + tree, file=logFp)
                shutil.rmtree(tree)

########################################################################
# get the OS type from the /etc/os-release file in linux

def getOSType():

    global osId, osVersion
    osId = "unknown"
    osVersion = "unknown"

    if sys.platform == "darwin":
        osId = "darwin"
        return

    if (os.path.exists("/etc/os-release") == False):
        return

    osrelease_file = open("/etc/os-release", "rt")
    lines = osrelease_file.readlines()
    osrelease_file.close()
    for line in lines:
        if (line.find('ID=') == 0):
            osId = line.split('=')[1].replace('"', '').strip()
        elif (line.find('VERSION_ID=') == 0):
            osVersion = line.split('=')[1].replace('"', '').strip()

########################################################################
# prepare log file

def prepareLogFile(logFileName):

    global logFp

    logFp.close()
    logPath = os.path.join(options.logDir, logFileName + ".log");
    if (logPath.find('no-logging') >= 0):
        return logPath
    print("========================= " + logFileName + " =========================", file=sys.stderr)
    if (options.verbose):
        print("====>> Creating log file: " + logPath + " <<==", file=sys.stderr)
    logFp = open(logPath, "w+")
    logFp.write("===========================================\n")
    logFp.write("Log file from script: " + thisScriptName + "\n")
    logFp.write(logFileName + "\n")

    return logPath

########################################################################
# Run a command in a shell, wait for it to complete

def shellCmd(cmd):

    print("Running cmd:", cmd, file=sys.stderr)
    
    if (options.verbose):
        cmdToRun = cmd
    elif (logPath.find('no-logging') >= 0):
        cmdToRun = cmd
    else:
        print("Log file is:", logPath, file=sys.stderr)
        print("    ....", file=sys.stderr)
        cmdToRun = cmd + " 1>> " + logPath + " 2>&1"

    try:
        retcode = subprocess.check_call(cmdToRun, shell=True)
        if retcode != 0:
            print("Child exited with code: ", retcode, file=sys.stderr)
            sys.exit(1)
        else:
            if (options.verbose):
                print("Child returned code: ", retcode, file=sys.stderr)
    except OSError as e:
        print("Execution failed:", e, file=sys.stderr)
        sys.exit(1)

    print("    done", file=sys.stderr)
    
########################################################################
# Run - entry point

if __name__ == "__main__":
   main()
