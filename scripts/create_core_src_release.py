#!/usr/bin/env python3

#===========================================================================
#
# Create an LROSE source release
#
# The tar file is made with 'git archive' from the lrose-core tag, so it
# holds exactly the tracked files, less those marked export-ignore in
# lrose-core's .gitattributes (deprecated/, Makefile.legacy). Added to
# it: ReleaseInfo.txt, the color scales from lrose-displays (share/),
# and the netCDF build scripts from lrose-netcdf.
#
# The release builds with plain cmake:
#   cmake -S . -B build/default ; cmake --build build/default ; cmake --install build/default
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

def main():

    # globals

    global thisScriptName
    thisScriptName = os.path.basename(__file__)

    global homeDir
    homeDir = os.environ['HOME']

    global releaseInfoName
    releaseInfoName = "ReleaseInfo.txt"
    
    global releaseDir
    global tmpDir
    global coreDir
    global codebaseDir
    global versionStr
    global argsStr
    global releaseName
    global tarName
    global tarDir
    global debugStr
    global logPath
    global logFp

    global options

    # parse the command line

    usage = "usage: %prog [options]"
    releaseDirDefault = os.path.join(homeDir, 'releases')
    logDirDefault = '/tmp/logs/create_core_src_release'
    parser = OptionParser(usage)
    parser.add_option('--debug',
                      dest='debug', default=True,
                      action="store_true",
                      help='Set debugging on')
    parser.add_option('--verbose',
                      dest='verbose', default=False,
                      action="store_true",
                      help='Set verbose debugging on')
    parser.add_option('--osx',
                      dest='osx', default=False,
                      action="store_true",
                      help='Configure for MAC OSX')
    parser.add_option('--package',
                      dest='package', default='lrose-core',
                      help='Package name. Only lrose-core (default) is supported.')
    parser.add_option('--releaseDir',
                      dest='releaseTopDir', default=releaseDirDefault,
                      help='Top-level release dir, default: ' + releaseDirDefault)
    parser.add_option('--tag',
                      dest='tag', default="master",
                      help='Tag for cloning from git, default master')
    parser.add_option('--logDir',
                      dest='logDir', default=logDirDefault,
                      help='Log dir, default: ' + logDirDefault)
    parser.add_option('--force',
                      dest='force', default=False,
                      action="store_true",
                      help='force, do not request user to check it is OK to proceed')

    (options, args) = parser.parse_args()
    
    if (options.verbose):
        options.debug = True

    # check package name

    if (options.package != "lrose-core") :
        print("ERROR: invalid package name: %s:" % options.package, file=sys.stderr)
        print("  options: lrose-core", file=sys.stderr)
        sys.exit(1)
        
    debugStr = " "
    if (options.verbose):
        debugStr = " --verbose "
    elif (options.debug):
        debugStr = " --debug "
    if (options.osx):
        argsStr = debugStr + " --osx "
    else:
        argsStr = debugStr

    # runtime

    now = time.gmtime()
    nowTime = datetime(now.tm_year, now.tm_mon, now.tm_mday,
                       now.tm_hour, now.tm_min, now.tm_sec)
    versionStr = nowTime.strftime("%Y%m%d")

    # set directories

    releaseDir = os.path.join(options.releaseTopDir, options.package)
    if (options.osx):
        releaseDir = os.path.join(releaseDir, "osx")
    tmpDir = os.path.join(releaseDir, "tmp")
    coreDir = os.path.join(tmpDir, "lrose-core")
    codebaseDir = os.path.join(coreDir, "codebase")

    # compute release name and dir name

    if (options.osx):
        releaseName = options.package + "-" + versionStr + ".src.mac_osx"
    else:
        releaseName = options.package + "-" + versionStr + ".src"
    tarName = releaseName + ".tgz"
    tarDir = os.path.join(coreDir, releaseName)

    # initialize logging

    if (os.path.isdir(options.logDir) == False):
        os.makedirs(options.logDir)
    logPath = os.path.join(options.logDir, "master");
    logFp = open(logPath, "w+")

    if (options.debug):
        print("Running %s:" % thisScriptName, file=sys.stderr)
        print("  package: ", options.package, file=sys.stderr)
        print("  osx: ", options.osx, file=sys.stderr)
        print("  releaseTopDir: ", options.releaseTopDir, file=sys.stderr)
        print("  releaseDir: ", releaseDir, file=sys.stderr)
        print("  logDir: ", options.logDir, file=sys.stderr)
        print("  tmpDir: ", tmpDir, file=sys.stderr)
        print("  force: ", options.force, file=sys.stderr)
        print("  versionStr: ", versionStr, file=sys.stderr)
        print("  releaseName: ", releaseName, file=sys.stderr)
        print("  tarName: ", tarName, file=sys.stderr)
        
    # save previous releases

    savePrevReleases()

    # create tmp dir

    createTmpDir()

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

    # create the release information file
    
    createReleaseInfoFile()

    # create the tar file

    logPath = prepareLogFile("create-tar-file");
    createTarFile()

    # create the brew formula for OSX builds

    #if (options.osx):
    logPath = prepareLogFile("create-brew-formula");
    createBrewFormula()

    # move the tar file up into release dir

    os.chdir(releaseDir)
    os.rename(os.path.join(coreDir, tarName),
              os.path.join(releaseDir, tarName))
              
    # delete the tmp dir

    shutil.rmtree(tmpDir)

    logFp.close()
    sys.exit(0)

########################################################################
# move previous releases

def savePrevReleases():

    if (os.path.isdir(releaseDir) == False):
        return
    
    os.chdir(releaseDir)
    prevDirPath = os.path.join(releaseDir, 'previous_releases')

    # remove if file instead of dir

    if (os.path.isfile(prevDirPath)):
        os.remove(prevDirPath)

    # ensure dir exists
    
    if (os.path.isdir(prevDirPath) == False):
        os.makedirs(prevDirPath)

    # get old releases

    pattern = options.package + "-????????*.tgz"
    oldReleases = glob.glob(pattern)

    for name in oldReleases:
        newName = os.path.join(prevDirPath, name)
        if (options.debug):
            print("saving oldRelease: ", name, file=logFp)
            print("to: ", newName, file=logFp)
        os.rename(name, newName)

########################################################################
# create the tmp dir

def createTmpDir():

    # check if exists already

    if (os.path.isdir(tmpDir)):

        if (options.force == False):
            print(("WARNING: you are about to remove all contents in dir: " + tmpDir))
            print("===============================================")
            contents = os.listdir(tmpDir)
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

        shutil.rmtree(tmpDir)

    # make it clean

    if (os.path.isdir(tmpDir) == False):
        os.makedirs(tmpDir)

########################################################################
# check out repos from git

def gitCheckout():

    os.chdir(tmpDir)
    shellCmd("git clone --branch " + options.tag +
             " https://github.com/NCAR/lrose-core")
    shellCmd("git clone https://github.com/NCAR/lrose-netcdf")
    shellCmd("git clone https://github.com/NCAR/lrose-displays")

    # os.chdir(os.path.join(tmpDir, "lrose-core"))
    # shellCmd("git clone https://github.com/mmbell/fractl")
    # shellCmd("git clone https://github.com/mmbell/vortrac")
    # shellCmd("git clone https://github.com/mmbell/samurai")

########################################################################
# write release information file

def createReleaseInfoFile():

    global releaseInfoName

    # go to core dir
    os.chdir(coreDir)

    # open info file

    releaseInfoPath = os.path.join(coreDir, releaseInfoName)
    info = open(releaseInfoPath, 'w')

    # write release info

    info.write("package:" + options.package + "\n")
    info.write("version:" + versionStr + "\n")
    info.write("release:" + releaseName + "\n")

    # close

    info.close()

    # copy it up into the release dir

    shellCmd("rsync -av " + releaseInfoName + " " + releaseDir)


########################################################################
# create the tar file

def createTarFile():

    # export the tracked lrose-core files into the tar dir, using
    # git archive, which leaves out paths marked export-ignore

    os.chdir(coreDir)
    shellCmd("git archive --format=tar --prefix=" + releaseName + "/ HEAD" +
             " | tar -x -f - -C " + coreDir)

    # add the release information file

    os.rename(releaseInfoName, os.path.join(tarDir, releaseInfoName))

    # move netcdf support into tar dir

    netcdfDir = os.path.join(tmpDir, "lrose-netcdf")
    netcdfSubDir = os.path.join(tarDir, "lrose-netcdf")
    if (os.path.isdir(netcdfSubDir) == False):
        os.makedirs(netcdfSubDir)

    # Copy the color-scales dir from lrose-displays into tar dir (under share)
    
    displaysDir = os.path.join(tmpDir, "lrose-displays/color_scales")
    displaysSubDir = os.path.join(tarDir, "share/")
    if (os.path.isdir(displaysSubDir) == False):
        os.makedirs(displaysSubDir)
    shellCmd("rsync -av " + displaysDir + " " + displaysSubDir)

    # copy scripts for netcdf build

    name = "build_and_install_netcdf"
    os.rename(os.path.join(netcdfDir, name),
              os.path.join(netcdfSubDir, name))
    name = "build_and_install_netcdf.osx"
    os.rename(os.path.join(netcdfDir, name),
              os.path.join(netcdfSubDir, name))

    for name in [ "README.md", "tar_files" ]:
        os.rename(os.path.join(netcdfDir, name),
                  os.path.join(netcdfSubDir, name))

    # create the tar file

    shellCmd("tar cvfzh " + tarName + " " + releaseName)
    
########################################################################
# template for brew formula using autoconf

formulaBodyAuto = """

require 'formula'

class LroseCore < Formula

  homepage 'https://github.com/NCAR/lrose-core'

  url '{0}'
  version '{1}'
  sha256 '{2}'

  depends_on 'hdf5'
  depends_on 'netcdf'
  depends_on 'udunits'
  depends_on 'fftw'
  depends_on 'flex'
  depends_on 'jpeg'
  depends_on 'libpng'
  depends_on 'libzip'
  depends_on 'qt6'
  depends_on 'pkg-config'
  depends_on 'cmake'
  depends_on 'rsync'
  depends_on 'libx11'
  depends_on 'libxext'

  def install

    ENV["PKG_CONFIG_PATH"] = "/usr/local/opt/qt@5/lib/pkgconfig"
    ENV['LROSE_INSTALL_DIR'] = prefix
    Dir.chdir("codebase")
    system
    system "./configure", "--disable-dependency-tracking", "--prefix=#{{prefix}}"
    system "make install"
    Dir.chdir("..")
    system "rsync", "-av", "share", "#{{prefix}}"

  end

  def test
    system "#{{bin}}/RadxPrint", "-h"
  end

end
"""

########################################################################
# template for brew formula using cmake

formulaBodyCmake = """

require 'formula'

class LroseCore < Formula

  homepage 'https://github.com/NCAR/lrose-core'

  url '{0}'
  version '{1}'
  sha256 '{2}'
  license 'BSD'

  depends_on "cmake" => :build
  depends_on "pkg-config" => :build

  depends_on 'hdf5'
  depends_on 'netcdf'
  depends_on 'udunits'
  depends_on 'fftw'
  depends_on 'flex'
  depends_on 'jpeg'
  depends_on 'libpng'
  depends_on 'libzip'
  depends_on 'qt6'
  depends_on 'rsync'
  depends_on 'libx11'
  depends_on 'libxext'

  def install

    args = std_cmake_args + %w[
       -DCMAKE_VERBOSE_MAKEFILE=OFF
       -DCMAKE_RULE_MESSAGES=OFF
       -DCMAKE_MESSAGE_LOG_LEVEL=NOTICE
    ]

    system "cmake", "-S", ".", "-B", "build/default", *args, "-Wno-dev"
    system "cmake", "--build", "build/default"
    system "cmake", "--install", "build/default"
    (share).install "share"

  end

#    # install the color scales
#    system "rsync", "-av", "share", "#{{prefix}}"

  def test
    system "#{{bin}}/RadxPrint", "-h"
  end

end
"""

########################################################################
# create the brew formula for OSX builds

def buildLroseCoreFormula(tar_url, tar_name, formula_name):

    # os.chdir(coreDir)

    """ build a Homebrew forumula file for lrose-core """	
    dash = tar_name.find('-')
    period = tar_name.find('.', dash)
    version = tar_name[dash+1:period]
    result = subprocess.check_output(("sha256sum", tar_name))
    checksum = result.split()[0].decode('ascii')
    formula = formulaBodyCmake.format(tar_url, version, checksum)
    outf = open(formula_name, 'w')
    outf.write(formula)
    outf.close()

########################################################################
# create the brew formula for OSX builds

def createBrewFormula():

    # go to core dir

    os.chdir(coreDir)

    tarUrl = "https://github.com/NCAR/lrose-core/releases/download/" + \
             options.package + "-" + versionStr + "/" + tarName
    formulaName = options.package + ".rb"

    buildLroseCoreFormula(tarUrl, tarName, formulaName)
    
    # move it up into the release dir

    os.rename(os.path.join(coreDir, formulaName),
              os.path.join(releaseDir, formulaName))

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

    return logPath

########################################################################
# Run a command in a shell, wait for it to complete

def shellCmd(cmd):

    print("Running cmd:", cmd, file=sys.stderr)
    
    if (logPath.find('no-logging') >= 0):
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
