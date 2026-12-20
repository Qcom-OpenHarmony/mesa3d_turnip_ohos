#!/usr/bin/env python3
"""
Apply OpenHarmony 7.0 Vulkan WSI + External Memory extensions
(VK_OHOS_native_buffer + VK_OHOS_external_memory) cleanly onto upstream Mesa Turnip.
Idempotent: safe to run repeatedly before meson/ninja builds.
"""
import os
import sys

MESA_SRC = sys.argv[1] if len(sys.argv) > 1 else "/home/ohctf/port_work/mesa_src_upstream"


def patch_file(rel_path, marker, old, new):
    path = os.path.join(MESA_SRC, rel_path)
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if marker in text:
        print(f"  [skip] {rel_path} (already patched)")
        return
    if old not in text:
        raise RuntimeError(f"Anchor not found in {rel_path}:\n{old[:200]}")
    text = text.replace(old, new, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"  [ok]   {rel_path}")


def write_new(rel_path, content):
    path = os.path.join(MESA_SRC, rel_path)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            if f.read() == content:
                print(f"  [skip] {rel_path} (unchanged)")
                return
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  [ok]   {rel_path}")


# 1. include/vulkan/vulkan_ohos.h: add VK_OHOS_native_buffer + legacy handle bit alias
VULKAN_OHOS_ADD = """
#ifndef VK_EXTERNAL_MEMORY_HANDLE_TYPE_OHOS_NATIVE_BUFFER_BIT_OHOS
#define VK_EXTERNAL_MEMORY_HANDLE_TYPE_OHOS_NATIVE_BUFFER_BIT_OHOS ((VkExternalMemoryHandleTypeFlagBits)0x00002000)
#endif

// VK_OHOS_native_buffer (OpenHarmony WSI loader <-> ICD extension)
#ifndef VK_OHOS_native_buffer
#define VK_OHOS_native_buffer 1
struct OHBufferHandle;
#define VK_OHOS_NATIVE_BUFFER_SPEC_VERSION 1
#define VK_OHOS_NATIVE_BUFFER_EXTENSION_NAME "VK_OHOS_native_buffer"

#ifndef VK_STRUCTURE_TYPE_NATIVE_BUFFER_OHOS
#define VK_STRUCTURE_TYPE_NATIVE_BUFFER_OHOS ((VkStructureType)1000453001)
#endif
#ifndef VK_STRUCTURE_TYPE_SWAPCHAIN_IMAGE_CREATE_INFO_OHOS
#define VK_STRUCTURE_TYPE_SWAPCHAIN_IMAGE_CREATE_INFO_OHOS ((VkStructureType)1000453002)
#endif
#ifndef VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PRESENTATION_PROPERTIES_OHOS
#define VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PRESENTATION_PROPERTIES_OHOS ((VkStructureType)1000453003)
#endif

typedef enum VkSwapchainImageUsageFlagBitsOHOS {
    VK_SWAPCHAIN_IMAGE_USAGE_SHARED_BIT_OHOS = 0x00000001,
    VK_SWAPCHAIN_IMAGE_USAGE_FLAG_BITS_MAX_ENUM_OHOS = 0x7FFFFFFF
} VkSwapchainImageUsageFlagBitsOHOS;
typedef VkFlags VkSwapchainImageUsageFlagsOHOS;

typedef struct VkNativeBufferOHOS {
    VkStructureType         sType;
    const void*             pNext;
    struct OHBufferHandle*  handle;
} VkNativeBufferOHOS;

typedef struct VkSwapchainImageCreateInfoOHOS {
    VkStructureType                   sType;
    const void*                       pNext;
    VkSwapchainImageUsageFlagsOHOS    usage;
} VkSwapchainImageCreateInfoOHOS;

typedef struct VkPhysicalDevicePresentationPropertiesOHOS {
    VkStructureType    sType;
    void*              pNext;
    VkBool32           sharedImage;
} VkPhysicalDevicePresentationPropertiesOHOS;

typedef VkResult (VKAPI_PTR *PFN_vkGetSwapchainGrallocUsageOHOS)(VkDevice device, VkFormat format, VkImageUsageFlags imageUsage, uint64_t* grallocUsage);
typedef VkResult (VKAPI_PTR *PFN_vkAcquireImageOHOS)(VkDevice device, VkImage image, int32_t nativeFenceFd, VkSemaphore semaphore, VkFence fence);
typedef VkResult (VKAPI_PTR *PFN_vkQueueSignalReleaseImageOHOS)(VkQueue queue, uint32_t waitSemaphoreCount, const VkSemaphore* pWaitSemaphores, VkImage image, int32_t* pNativeFenceFd);

#ifndef VK_NO_PROTOTYPES
VKAPI_ATTR VkResult VKAPI_CALL vkGetSwapchainGrallocUsageOHOS(
    VkDevice                                    device,
    VkFormat                                    format,
    VkImageUsageFlags                           imageUsage,
    uint64_t*                                   grallocUsage);

VKAPI_ATTR VkResult VKAPI_CALL vkAcquireImageOHOS(
    VkDevice                                    device,
    VkImage                                     image,
    int32_t                                     nativeFenceFd,
    VkSemaphore                                 semaphore,
    VkFence                                     fence);

VKAPI_ATTR VkResult VKAPI_CALL vkQueueSignalReleaseImageOHOS(
    VkQueue                                     queue,
    uint32_t                                    waitSemaphoreCount,
    const VkSemaphore*                          pWaitSemaphores,
    VkImage                                     image,
    int32_t*                                    pNativeFenceFd);
#endif
#endif /* VK_OHOS_native_buffer */

#ifdef __cplusplus
}
#endif
"""

patch_file(
    "include/vulkan/vulkan_ohos.h",
    "VK_OHOS_NATIVE_BUFFER_EXTENSION_NAME",
    "#ifdef __cplusplus\n}\n#endif",
    VULKAN_OHOS_ADD,
)

# 2. src/vulkan/util/vk_extensions.py: enable VK_OHOS_native_buffer like VK_ANDROID_native_buffer
patch_file(
    "src/vulkan/util/vk_extensions.py",
    "VK_OHOS_native_buffer",
    "        if name == 'VK_ANDROID_native_buffer':\n            assert not supported\n            supported = ['vulkan']",
    "        if name in ('VK_ANDROID_native_buffer', 'VK_OHOS_native_buffer'):\n            assert not supported\n            supported = ['vulkan']",
)

# 3. src/vulkan/runtime/vk_device_memory.c: recognize VkImportNativeBufferInfoOHOS
patch_file(
    "src/vulkan/runtime/vk_device_memory.c",
    "VK_STRUCTURE_TYPE_IMPORT_NATIVE_BUFFER_INFO_OHOS",
    """      case VK_STRUCTURE_TYPE_IMPORT_MEMORY_FD_INFO_KHR: {""",
    """#ifdef VK_USE_PLATFORM_OHOS
      case VK_STRUCTURE_TYPE_IMPORT_NATIVE_BUFFER_INFO_OHOS: {
         const VkImportNativeBufferInfoOHOS *ohos_info = ext;
         if (ohos_info->buffer) {
            mem->import_handle_type =
               VK_EXTERNAL_MEMORY_HANDLE_TYPE_OH_NATIVE_BUFFER_BIT_OHOS;
         }
         break;
      }
#endif

      case VK_STRUCTURE_TYPE_IMPORT_MEMORY_FD_INFO_KHR: {""",
)

# 4. src/freedreno/vulkan/tu_ohos.h
TU_OHOS_H = """/*
 * OpenHarmony 7.0 WSI + External Memory support for Mesa Turnip (Adreno KGSL)
 */
#ifndef TU_OHOS_H
#define TU_OHOS_H

#ifdef VK_USE_PLATFORM_OHOS

#include <stdint.h>
#include <vulkan/vulkan.h>

struct tu_device;
struct tu_image;
struct tu_device_memory;

typedef struct OhosBufferHandle {
   int32_t fd;
   int32_t width;
   int32_t stride;
   int32_t height;
   int32_t size;
   int32_t format;
   uint64_t usage;
   void *virAddr;
   uint64_t phyAddr;
   uint32_t reserveFds;
   uint32_t reserveInts;
   int32_t reserve[0];
} OhosBufferHandle;

const OhosBufferHandle *tu_ohos_get_buffer_handle(const struct OH_NativeBuffer *buffer);
void tu_ohos_ref_buffer(struct OH_NativeBuffer *buffer);
void tu_ohos_unref_buffer(struct OH_NativeBuffer *buffer);
VkFormat tu_ohos_format_to_vk(int32_t ohos_fmt);
bool tu_ohos_is_external_handle_type(VkExternalMemoryHandleTypeFlags handle_types);
VkResult tu_ohos_import_anb_memory(struct tu_device *device,
                                   struct tu_image *image,
                                   const OhosBufferHandle *bh,
                                   const VkAllocationCallbacks *alloc);

#endif /* VK_USE_PLATFORM_OHOS */
#endif /* TU_OHOS_H */
"""
write_new("src/freedreno/vulkan/tu_ohos.h", TU_OHOS_H)

# 5. src/freedreno/vulkan/tu_ohos.cc
TU_OHOS_CC = """/*
 * OpenHarmony 7.0 VK_OHOS_native_buffer + VK_OHOS_external_memory
 * implementation for Mesa Turnip (Adreno 840 KGSL).
 */

#ifdef VK_USE_PLATFORM_OHOS

#include <dlfcn.h>
#include <errno.h>
#include <unistd.h>
#include <string.h>

#include "tu_device.h"
#include "tu_image.h"
#include "tu_ohos.h"
#include "vk_log.h"
#include "vk_queue.h"
#include "vk_util.h"
#include "util/u_math.h"

typedef const OhosBufferHandle *(*PFN_OH_NativeBuffer_GetBufferHandle)(const struct OH_NativeBuffer *);
typedef int32_t (*PFN_OH_NativeBuffer_Reference)(struct OH_NativeBuffer *);
typedef int32_t (*PFN_OH_NativeBuffer_Unreference)(struct OH_NativeBuffer *);

static struct {
   bool initialized;
   PFN_OH_NativeBuffer_GetBufferHandle get_handle;
   PFN_OH_NativeBuffer_Reference ref;
   PFN_OH_NativeBuffer_Unreference unref;
} g_ohos_nb_syms;

static void
tu_ohos_init_nb_syms(void)
{
   if (g_ohos_nb_syms.initialized)
      return;
   g_ohos_nb_syms.initialized = true;

   void *lib = dlopen("libnative_buffer.so", RTLD_LAZY | RTLD_LOCAL);
   if (!lib)
      lib = dlopen("/system/lib64/chipset-sdk-sp/libnative_buffer.so", RTLD_LAZY | RTLD_LOCAL);
   if (!lib)
      lib = dlopen("/system/lib64/platformsdk/libnative_buffer.so", RTLD_LAZY | RTLD_LOCAL);

   void *scope = lib ? lib : RTLD_DEFAULT;
   g_ohos_nb_syms.get_handle = (PFN_OH_NativeBuffer_GetBufferHandle)dlsym(scope, "OH_NativeBuffer_GetBufferHandle");
   g_ohos_nb_syms.ref = (PFN_OH_NativeBuffer_Reference)dlsym(scope, "OH_NativeBuffer_Reference");
   g_ohos_nb_syms.unref = (PFN_OH_NativeBuffer_Unreference)dlsym(scope, "OH_NativeBuffer_Unreference");
}

const OhosBufferHandle *
tu_ohos_get_buffer_handle(const struct OH_NativeBuffer *buffer)
{
   if (!buffer)
      return NULL;
   tu_ohos_init_nb_syms();
   if (g_ohos_nb_syms.get_handle)
      return g_ohos_nb_syms.get_handle(buffer);
   return NULL;
}

void
tu_ohos_ref_buffer(struct OH_NativeBuffer *buffer)
{
   if (!buffer)
      return;
   tu_ohos_init_nb_syms();
   if (g_ohos_nb_syms.ref)
      g_ohos_nb_syms.ref(buffer);
}

void
tu_ohos_unref_buffer(struct OH_NativeBuffer *buffer)
{
   if (!buffer)
      return;
   tu_ohos_init_nb_syms();
   if (g_ohos_nb_syms.unref)
      g_ohos_nb_syms.unref(buffer);
}

bool
tu_ohos_is_external_handle_type(VkExternalMemoryHandleTypeFlags handle_types)
{
   return (handle_types & (VK_EXTERNAL_MEMORY_HANDLE_TYPE_OH_NATIVE_BUFFER_BIT_OHOS |
                           VK_EXTERNAL_MEMORY_HANDLE_TYPE_OHOS_NATIVE_BUFFER_BIT_OHOS)) != 0;
}

VkFormat
tu_ohos_format_to_vk(int32_t ohos_fmt)
{
   /* OHOS DisplayComposerType PixelFormat enum */
   switch (ohos_fmt) {
   case 3:  /* PIXEL_FMT_RGB_565 */
      return VK_FORMAT_R5G6B5_UNORM_PACK16;
   case 5:  /* PIXEL_FMT_RGBX_4444 */
   case 6:  /* PIXEL_FMT_RGBA_4444 */
      return VK_FORMAT_R4G4B4A4_UNORM_PACK16;
   case 8:  /* PIXEL_FMT_RGBX_5551 */
   case 9:  /* PIXEL_FMT_RGBA_5551 */
      return VK_FORMAT_R5G5B5A1_UNORM_PACK16;
   case 11: /* PIXEL_FMT_RGBX_8888 */
   case 12: /* PIXEL_FMT_RGBA_8888 */
      return VK_FORMAT_R8G8B8A8_UNORM;
   case 13: /* PIXEL_FMT_RGB_888 */
      return VK_FORMAT_R8G8B8_UNORM;
   case 14: /* PIXEL_FMT_BGR_565 */
      return VK_FORMAT_B5G6R5_UNORM_PACK16;
   case 19: /* PIXEL_FMT_BGRX_8888 */
   case 20: /* PIXEL_FMT_BGRA_8888 */
      return VK_FORMAT_B8G8R8A8_UNORM;
   case 24: /* PIXEL_FMT_YCBCR_420_SP (NV12) */
   case 25: /* PIXEL_FMT_YCRCB_420_SP (NV21) */
      return VK_FORMAT_G8_B8R8_2PLANE_420_UNORM;
   case 28: /* PIXEL_FMT_YCBCR_420_P */
   case 29: /* PIXEL_FMT_YCRCB_420_P */
      return VK_FORMAT_G8_B8_R8_3PLANE_420_UNORM;
   case 34: /* PIXEL_FMT_RGBA_1010102 */
      return VK_FORMAT_A2B10G10R10_UNORM_PACK32;
   default:
      return VK_FORMAT_R8G8B8A8_UNORM;
   }
}

VkResult
tu_ohos_import_anb_memory(struct tu_device *device,
                          struct tu_image *image,
                          const OhosBufferHandle *bh,
                          const VkAllocationCallbacks *alloc)
{
   if (!bh || bh->fd < 0)
      return vk_error(device, VK_ERROR_INVALID_EXTERNAL_HANDLE);

   int dup_fd = dup(bh->fd);
   if (dup_fd < 0)
      return vk_error(device, VK_ERROR_OUT_OF_HOST_MEMORY);

   off_t fd_size = lseek(dup_fd, 0, SEEK_END);
   VkDeviceSize alloc_size = (fd_size > 0) ? (VkDeviceSize)fd_size : (VkDeviceSize)bh->size;
   if (alloc_size < image->total_size)
      alloc_size = image->total_size;

   VkImportMemoryFdInfoKHR import_info = {
      .sType = VK_STRUCTURE_TYPE_IMPORT_MEMORY_FD_INFO_KHR,
      .pNext = NULL,
      .handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT,
      .fd = dup_fd,
   };
   VkMemoryDedicatedAllocateInfo dedicated_info = {
      .sType = VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO,
      .pNext = &import_info,
      .image = tu_image_to_handle(image),
      .buffer = VK_NULL_HANDLE,
   };
   VkMemoryAllocateInfo alloc_info = {
      .sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,
      .pNext = &dedicated_info,
      .allocationSize = alloc_size,
      .memoryTypeIndex = 0,
   };

   VkDeviceMemory mem_handle = VK_NULL_HANDLE;
   VkResult result = tu_AllocateMemory(tu_device_to_handle(device),
                                       &alloc_info, alloc, &mem_handle);
   if (result != VK_SUCCESS) {
      close(dup_fd);
      return result;
   }

   VkBindImageMemoryInfo bind_info = {
      .sType = VK_STRUCTURE_TYPE_BIND_IMAGE_MEMORY_INFO,
      .pNext = NULL,
      .image = tu_image_to_handle(image),
      .memory = mem_handle,
      .memoryOffset = 0,
   };
   result = tu_BindImageMemory2(tu_device_to_handle(device), 1, &bind_info);
   if (result != VK_SUCCESS) {
      tu_FreeMemory(tu_device_to_handle(device), mem_handle, alloc);
      return result;
   }

   image->ohos_anb_memory = mem_handle;
   return VK_SUCCESS;
}

VKAPI_ATTR VkResult VKAPI_CALL
tu_GetSwapchainGrallocUsageOHOS(VkDevice _device,
                                VkFormat format,
                                VkImageUsageFlags imageUsage,
                                uint64_t *grallocUsage)
{
   (void)_device;
   (void)format;
   (void)imageUsage;
   if (!grallocUsage)
      return VK_ERROR_INITIALIZATION_FAILED;

   /* HBM_USE_MEM_DMA | HBM_USE_HW_RENDER | HBM_USE_HW_TEXTURE | HBM_USE_HW_COMPOSER */
   *grallocUsage |= (1ULL << 3) | (1ULL << 8) | (1ULL << 9) | (1ULL << 10);
   return VK_SUCCESS;
}

VKAPI_ATTR VkResult VKAPI_CALL
tu_AcquireImageOHOS(VkDevice _device,
                    VkImage image,
                    int32_t nativeFenceFd,
                    VkSemaphore semaphore,
                    VkFence fence)
{
   VK_FROM_HANDLE(tu_device, device, _device);
   (void)image;
   VkResult result = VK_SUCCESS;

   int semaphore_fd = -1, fence_fd = -1;
   if (nativeFenceFd >= 0) {
      if (semaphore != VK_NULL_HANDLE && fence != VK_NULL_HANDLE) {
         semaphore_fd = nativeFenceFd;
         fence_fd = dup(nativeFenceFd);
         if (fence_fd < 0) {
            close(nativeFenceFd);
            return vk_error(device, VK_ERROR_OUT_OF_HOST_MEMORY);
         }
      } else if (semaphore != VK_NULL_HANDLE) {
         semaphore_fd = nativeFenceFd;
      } else if (fence != VK_NULL_HANDLE) {
         fence_fd = nativeFenceFd;
      } else {
         close(nativeFenceFd);
      }
   }

   if (semaphore != VK_NULL_HANDLE) {
      const VkImportSemaphoreFdInfoKHR info = {
         .sType = VK_STRUCTURE_TYPE_IMPORT_SEMAPHORE_FD_INFO_KHR,
         .pNext = NULL,
         .semaphore = semaphore,
         .flags = VK_SEMAPHORE_IMPORT_TEMPORARY_BIT,
         .handleType = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT,
         .fd = semaphore_fd,
      };
      result = device->vk.dispatch_table.ImportSemaphoreFdKHR(_device, &info);
      if (result == VK_SUCCESS)
         semaphore_fd = -1;
   }

   if (result == VK_SUCCESS && fence != VK_NULL_HANDLE) {
      const VkImportFenceFdInfoKHR info = {
         .sType = VK_STRUCTURE_TYPE_IMPORT_FENCE_FD_INFO_KHR,
         .pNext = NULL,
         .fence = fence,
         .flags = VK_FENCE_IMPORT_TEMPORARY_BIT,
         .handleType = VK_EXTERNAL_FENCE_HANDLE_TYPE_SYNC_FD_BIT,
         .fd = fence_fd,
      };
      result = device->vk.dispatch_table.ImportFenceFdKHR(_device, &info);
      if (result == VK_SUCCESS)
         fence_fd = -1;
   }

   if (semaphore_fd >= 0)
      close(semaphore_fd);
   if (fence_fd >= 0)
      close(fence_fd);

   return result;
}

VKAPI_ATTR VkResult VKAPI_CALL
tu_QueueSignalReleaseImageOHOS(VkQueue _queue,
                               uint32_t waitSemaphoreCount,
                               const VkSemaphore *pWaitSemaphores,
                               VkImage image,
                               int32_t *pNativeFenceFd)
{
   VK_FROM_HANDLE(vk_queue, queue, _queue);
   struct vk_device *device = queue->base.device;
   (void)image;
   VkResult result;

   if (waitSemaphoreCount == 0) {
      *pNativeFenceFd = -1;
      return VK_SUCCESS;
   }

   if (queue->anb_semaphore == VK_NULL_HANDLE) {
      const VkExportSemaphoreCreateInfo export_info = {
         .sType = VK_STRUCTURE_TYPE_EXPORT_SEMAPHORE_CREATE_INFO,
         .pNext = NULL,
         .handleTypes = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT,
      };
      const VkSemaphoreCreateInfo create_info = {
         .sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO,
         .pNext = &export_info,
         .flags = 0,
      };
      result = device->dispatch_table.CreateSemaphore(
         vk_device_to_handle(device), &create_info, NULL, &queue->anb_semaphore);
      if (result != VK_SUCCESS)
         return result;
   }

   VkSemaphoreSubmitInfo *wait_infos =
      (VkSemaphoreSubmitInfo *)calloc(waitSemaphoreCount, sizeof(VkSemaphoreSubmitInfo));
   if (!wait_infos)
      return vk_error(device, VK_ERROR_OUT_OF_HOST_MEMORY);

   for (uint32_t i = 0; i < waitSemaphoreCount; i++) {
      wait_infos[i].sType = VK_STRUCTURE_TYPE_SEMAPHORE_SUBMIT_INFO;
      wait_infos[i].semaphore = pWaitSemaphores[i];
      wait_infos[i].stageMask = VK_PIPELINE_STAGE_2_TRANSFER_BIT;
   }

   const VkSemaphoreSubmitInfo signal_info = {
      .sType = VK_STRUCTURE_TYPE_SEMAPHORE_SUBMIT_INFO,
      .pNext = NULL,
      .semaphore = queue->anb_semaphore,
      .value = 0,
      .stageMask = VK_PIPELINE_STAGE_2_TRANSFER_BIT,
      .deviceIndex = 0,
   };

   const VkSubmitInfo2 submit_info = {
      .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO_2,
      .pNext = NULL,
      .flags = 0,
      .waitSemaphoreInfoCount = waitSemaphoreCount,
      .pWaitSemaphoreInfos = wait_infos,
      .commandBufferInfoCount = 0,
      .pCommandBufferInfos = NULL,
      .signalSemaphoreInfoCount = 1,
      .pSignalSemaphoreInfos = &signal_info,
   };

   result = device->dispatch_table.QueueSubmit2(_queue, 1, &submit_info, VK_NULL_HANDLE);
   free(wait_infos);
   if (result != VK_SUCCESS)
      return result;

   const VkSemaphoreGetFdInfoKHR get_fd = {
      .sType = VK_STRUCTURE_TYPE_SEMAPHORE_GET_FD_INFO_KHR,
      .pNext = NULL,
      .semaphore = queue->anb_semaphore,
      .handleType = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT,
   };
   int fd = -1;
   result = device->dispatch_table.GetSemaphoreFdKHR(
      vk_device_to_handle(device), &get_fd, &fd);
   if (result != VK_SUCCESS)
      return result;

   *pNativeFenceFd = fd;
   return VK_SUCCESS;
}

VKAPI_ATTR VkResult VKAPI_CALL
tu_GetNativeBufferPropertiesOHOS(VkDevice _device,
                                 const struct OH_NativeBuffer *buffer,
                                 VkNativeBufferPropertiesOHOS *pProperties)
{
   VK_FROM_HANDLE(tu_device, device, _device);
   if (!buffer || !pProperties)
      return vk_error(device, VK_ERROR_INVALID_EXTERNAL_HANDLE);

   const OhosBufferHandle *bh = tu_ohos_get_buffer_handle(buffer);
   if (!bh)
      return vk_error(device, VK_ERROR_INVALID_EXTERNAL_HANDLE);

   VkDeviceSize size = (VkDeviceSize)bh->size;
   if (bh->fd >= 0) {
      off_t fd_size = lseek(bh->fd, 0, SEEK_END);
      if (fd_size > 0)
         size = (VkDeviceSize)fd_size;
   }
   pProperties->allocationSize = size;
   pProperties->memoryTypeBits =
      (1u << device->physical_device->memory.type_count) - 1u;

   VkNativeBufferFormatPropertiesOHOS *fmt_props =
      vk_find_struct(pProperties->pNext, NATIVE_BUFFER_FORMAT_PROPERTIES_OHOS);
   if (fmt_props) {
      VkFormat vk_fmt = tu_ohos_format_to_vk(bh->format);
      fmt_props->format = vk_fmt;
      fmt_props->externalFormat =
         (vk_fmt == VK_FORMAT_UNDEFINED) ? (uint64_t)(uint32_t)bh->format : 0;
      fmt_props->formatFeatures =
         VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT |
         VK_FORMAT_FEATURE_SAMPLED_IMAGE_FILTER_LINEAR_BIT |
         VK_FORMAT_FEATURE_COLOR_ATTACHMENT_BIT |
         VK_FORMAT_FEATURE_COLOR_ATTACHMENT_BLEND_BIT |
         VK_FORMAT_FEATURE_BLIT_SRC_BIT |
         VK_FORMAT_FEATURE_BLIT_DST_BIT |
         VK_FORMAT_FEATURE_TRANSFER_SRC_BIT |
         VK_FORMAT_FEATURE_TRANSFER_DST_BIT;
      fmt_props->samplerYcbcrConversionComponents = {
         VK_COMPONENT_SWIZZLE_IDENTITY,
         VK_COMPONENT_SWIZZLE_IDENTITY,
         VK_COMPONENT_SWIZZLE_IDENTITY,
         VK_COMPONENT_SWIZZLE_IDENTITY,
      };
      fmt_props->suggestedYcbcrModel = VK_SAMPLER_YCBCR_MODEL_CONVERSION_RGB_IDENTITY;
      fmt_props->suggestedYcbcrRange = VK_SAMPLER_YCBCR_RANGE_ITU_FULL;
      fmt_props->suggestedXChromaOffset = VK_CHROMA_LOCATION_MIDPOINT;
      fmt_props->suggestedYChromaOffset = VK_CHROMA_LOCATION_MIDPOINT;
   }

   return VK_SUCCESS;
}

VKAPI_ATTR VkResult VKAPI_CALL
tu_GetMemoryNativeBufferOHOS(VkDevice _device,
                             const VkMemoryGetNativeBufferInfoOHOS *pInfo,
                             struct OH_NativeBuffer **pBuffer)
{
   VK_FROM_HANDLE(tu_device, device, _device);
   if (!pInfo || !pBuffer)
      return vk_error(device, VK_ERROR_INVALID_EXTERNAL_HANDLE);

   VK_FROM_HANDLE(tu_device_memory, mem, pInfo->memory);
   if (!mem || !mem->ohos_buffer)
      return vk_error(device, VK_ERROR_INVALID_EXTERNAL_HANDLE);

   tu_ohos_ref_buffer(mem->ohos_buffer);
   *pBuffer = mem->ohos_buffer;
   return VK_SUCCESS;
}

#endif /* VK_USE_PLATFORM_OHOS */
"""
write_new("src/freedreno/vulkan/tu_ohos.cc", TU_OHOS_CC)

# 6. src/freedreno/vulkan/meson.build: add tu_ohos.cc
patch_file(
    "src/freedreno/vulkan/meson.build",
    "'tu_ohos.cc'",
    "  'tu_image.cc',",
    "  'tu_image.cc',\n  'tu_ohos.cc',",
)

# 7. src/freedreno/vulkan/tu_device.h: add ohos_buffer/stride/size fields to tu_device_memory
patch_file(
    "src/freedreno/vulkan/tu_device.h",
    "ohos_buffer",
    "   /* for dedicated allocations */\n   struct tu_image *image;\n};",
    """   /* for dedicated allocations */
   struct tu_image *image;

#ifdef VK_USE_PLATFORM_OHOS
   struct OH_NativeBuffer *ohos_buffer;
   uint32_t ohos_stride;
   uint32_t ohos_size;
#endif
};""",
)

# 8. src/freedreno/vulkan/tu_image.h: add ohos_external/saved_ci/anb_memory fields to tu_image
patch_file(
    "src/freedreno/vulkan/tu_image.h",
    "ohos_anb_memory",
    "   uint64_t id;\n};",
    """   uint64_t id;

#ifdef VK_USE_PLATFORM_OHOS
   bool ohos_external;
   VkImageCreateInfo ohos_saved_ci;
   VkDeviceMemory ohos_anb_memory;
#endif
};""",
)

# 9. src/freedreno/vulkan/tu_device.cc: include tu_ohos.h, enable extensions, AllocateMemory/destroy
patch_file(
    "src/freedreno/vulkan/tu_device.cc",
    '#include "tu_ohos.h"',
    '#include "tu_device.h"',
    '#include "tu_device.h"\n#include "tu_ohos.h"',
)

patch_file(
    "src/freedreno/vulkan/tu_device.cc",
    ".OHOS_native_buffer = true",
    "      .ANDROID_native_buffer = has_gralloc,",
    """      .ANDROID_native_buffer = has_gralloc,
#ifdef VK_USE_PLATFORM_OHOS
      .OHOS_native_buffer = true,
      .OHOS_external_memory = true,
#endif""",
)

patch_file(
    "src/freedreno/vulkan/tu_device.cc",
    "tu_ohos_unref_buffer",
    "   if (mem->bo) {\n      vk_memory_budget_sub(device->physical_device->memory_budget, 0,\n                           mem->bo->size);\n      tu_bo_finish(device, mem->bo);\n   }",
    """   if (mem->bo) {
      vk_memory_budget_sub(device->physical_device->memory_budget, 0,
                           mem->bo->size);
      tu_bo_finish(device, mem->bo);
   }
#ifdef VK_USE_PLATFORM_OHOS
   if (mem->ohos_buffer) {
      tu_ohos_unref_buffer(mem->ohos_buffer);
      mem->ohos_buffer = NULL;
   }
#endif""",
)

patch_file(
    "src/freedreno/vulkan/tu_device.cc",
    "IMPORT_NATIVE_BUFFER_INFO_OHOS",
    """   const VkImportMemoryFdInfoKHR *fd_info =
      vk_find_struct_const(pAllocateInfo->pNext, IMPORT_MEMORY_FD_INFO_KHR);

   const uint64_t alignment = mem->vk.alignment;

   if (fd_info && fd_info->handleType) {""",
    """   const VkImportMemoryFdInfoKHR *fd_info =
      vk_find_struct_const(pAllocateInfo->pNext, IMPORT_MEMORY_FD_INFO_KHR);
#ifdef VK_USE_PLATFORM_OHOS
   const VkImportNativeBufferInfoOHOS *ohos_info =
      vk_find_struct_const(pAllocateInfo->pNext, IMPORT_NATIVE_BUFFER_INFO_OHOS);
#endif

   const uint64_t alignment = mem->vk.alignment;

#ifdef VK_USE_PLATFORM_OHOS
   if (ohos_info && ohos_info->buffer) {
      const OhosBufferHandle *bh = tu_ohos_get_buffer_handle(ohos_info->buffer);
      if (!bh || bh->fd < 0) {
         result = vk_error(device, VK_ERROR_INVALID_EXTERNAL_HANDLE);
      } else {
         off_t fd_size = lseek(bh->fd, 0, SEEK_END);
         uint64_t import_size = (fd_size > 0) ? (uint64_t)fd_size : (uint64_t)bh->size;
         if (import_size == 0)
            import_size = pAllocateInfo->allocationSize;
         result = tu_bo_init_dmabuf(device, &mem->bo, import_size,
                                    alignment, alloc_flags, bh->fd);
         if (result == VK_SUCCESS) {
            mem->size = import_size;
            mem->ohos_buffer = ohos_info->buffer;
            mem->ohos_stride = (uint32_t)bh->stride;
            mem->ohos_size = (uint32_t)import_size;
            tu_ohos_ref_buffer(mem->ohos_buffer);
         }
      }
   } else
#endif
   if (fd_info && fd_info->handleType) {""",
)

# Also allow allocationSize == 0 when importing OHOS native buffer
patch_file(
    "src/freedreno/vulkan/tu_device.cc",
    "ohos_import_zero_ok",
    "   if (pAllocateInfo->allocationSize == 0 && !mem->vk.ahardware_buffer) {",
    """#ifdef VK_USE_PLATFORM_OHOS
   /* ohos_import_zero_ok */
   const bool has_ohos_import =
      vk_find_struct_const(pAllocateInfo->pNext, IMPORT_NATIVE_BUFFER_INFO_OHOS) != NULL;
#else
   const bool has_ohos_import = false;
#endif
   if (pAllocateInfo->allocationSize == 0 && !mem->vk.ahardware_buffer && !has_ohos_import) {""",
)

# 10. src/freedreno/vulkan/tu_image.cc: handle VkNativeBufferOHOS + VK_OHOS_external_memory + bind pitch match + destroy
patch_file(
    "src/freedreno/vulkan/tu_image.cc",
    '#include "tu_ohos.h"',
    '#include "tu_image.h"',
    '#include "tu_image.h"\n#include "tu_ohos.h"',
)

patch_file(
    "src/freedreno/vulkan/tu_image.cc",
    "NATIVE_BUFFER_OHOS",
    """   result = TU_CALLX(device, tu_image_init)(device, image, pCreateInfo,
                                             modifier, plane_layouts,
                                             TU_IMAGE_ID_ASSIGN);
   if (result != VK_SUCCESS)
      goto fail;

   /* This section is removed by the optimizer for non-ANDROID builds */
   if (vk_image_is_android_native_buffer(&image->vk)) {
      result = vk_android_import_anb(&device->vk, pCreateInfo, alloc,
                                     &image->vk);
      if (result != VK_SUCCESS)
         goto fail;
   }""",
    """   {
#ifdef VK_USE_PLATFORM_OHOS
      const VkNativeBufferOHOS *ohos_nb =
         vk_find_struct_const(pCreateInfo->pNext, NATIVE_BUFFER_OHOS);
      const VkExternalMemoryImageCreateInfo *ohos_ext_mem =
         vk_find_struct_const(pCreateInfo->pNext, EXTERNAL_MEMORY_IMAGE_CREATE_INFO);
      VkImageCreateInfo ohos_local_ci = *pCreateInfo;
      const VkImageCreateInfo *effective_ci = pCreateInfo;
      if (ohos_nb && ohos_nb->handle) {
         const OhosBufferHandle *bh =
            reinterpret_cast<const OhosBufferHandle *>(ohos_nb->handle);
         memset(a_plane_layouts, 0, sizeof(a_plane_layouts));
         a_plane_layouts[0].offset = 0;
         a_plane_layouts[0].size = bh->size;
         a_plane_layouts[0].rowPitch = bh->stride;
         modifier = DRM_FORMAT_MOD_LINEAR;
         plane_layouts = a_plane_layouts;
         ohos_local_ci.tiling = VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT;
         effective_ci = &ohos_local_ci;
      } else if (ohos_ext_mem && tu_ohos_is_external_handle_type(ohos_ext_mem->handleTypes)) {
         modifier = DRM_FORMAT_MOD_LINEAR;
         image->ohos_external = true;
         image->ohos_saved_ci = *pCreateInfo;
         image->ohos_saved_ci.pNext = NULL;
         const VkExternalFormatOHOS *ext_fmt =
            vk_find_struct_const(pCreateInfo->pNext, EXTERNAL_FORMAT_OHOS);
         if (ohos_local_ci.format == VK_FORMAT_UNDEFINED && ext_fmt && ext_fmt->externalFormat) {
            ohos_local_ci.format = tu_ohos_format_to_vk((int32_t)ext_fmt->externalFormat);
            image->ohos_saved_ci.format = ohos_local_ci.format;
            effective_ci = &ohos_local_ci;
         }
      }
#else
      const VkImageCreateInfo *effective_ci = pCreateInfo;
#endif

      result = TU_CALLX(device, tu_image_init)(device, image, effective_ci,
                                                modifier, plane_layouts,
                                                TU_IMAGE_ID_ASSIGN);
      if (result != VK_SUCCESS)
         goto fail;

      /* This section is removed by the optimizer for non-ANDROID builds */
      if (vk_image_is_android_native_buffer(&image->vk)) {
         result = vk_android_import_anb(&device->vk, pCreateInfo, alloc,
                                        &image->vk);
         if (result != VK_SUCCESS)
            goto fail;
      }

#ifdef VK_USE_PLATFORM_OHOS
      if (ohos_nb && ohos_nb->handle) {
         const OhosBufferHandle *bh =
            reinterpret_cast<const OhosBufferHandle *>(ohos_nb->handle);
         result = tu_ohos_import_anb_memory(device, image, bh, alloc);
         if (result != VK_SUCCESS)
            goto fail;
      }
#endif
   }""",
)

patch_file(
    "src/freedreno/vulkan/tu_image.cc",
    "image->ohos_anb_memory",
    """   vk_image_destroy(&device->vk, pAllocator, &image->vk);
}

static VkResult
tu_image_bind""",
    """#ifdef VK_USE_PLATFORM_OHOS
   if (image->ohos_anb_memory != VK_NULL_HANDLE) {
      tu_FreeMemory(_device, image->ohos_anb_memory, pAllocator);
      image->ohos_anb_memory = VK_NULL_HANDLE;
   }
#endif

   vk_image_destroy(&device->vk, pAllocator, &image->vk);
}

static VkResult
tu_image_bind""",
)

patch_file(
    "src/freedreno/vulkan/tu_image.cc",
    "mem->ohos_stride",
    """   assert(mem);
   image->mem = mem;
   image->mem_offset = offset;
   image->iova = mem->iova + offset;""",
    """   assert(mem);
#ifdef VK_USE_PLATFORM_OHOS
   if (image->ohos_external && mem->ohos_stride > 0 &&
       image->layout[0].pitch0 != mem->ohos_stride) {
      VkSubresourceLayout ohos_planes[TU_MAX_PLANE_COUNT];
      memset(ohos_planes, 0, sizeof(ohos_planes));
      ohos_planes[0].offset = 0;
      ohos_planes[0].size = mem->ohos_size;
      ohos_planes[0].rowPitch = mem->ohos_stride;
      VkImageCreateInfo reinit_ci = image->ohos_saved_ci;
      reinit_ci.tiling = VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT;
      result = TU_CALLX(device, tu_image_init)(device, image, &reinit_ci,
                                               DRM_FORMAT_MOD_LINEAR,
                                               ohos_planes,
                                               TU_IMAGE_ID_NONE);
      if (result != VK_SUCCESS)
         return result;
   }
#endif
   image->mem = mem;
   image->mem_offset = offset;
   image->iova = mem->iova + offset;""",
)

# 11. src/freedreno/vulkan/tu_formats.cc: accept OHOS external memory handle types & VkNativeBufferUsageOHOS
patch_file(
    "src/freedreno/vulkan/tu_formats.cc",
    "VK_EXTERNAL_MEMORY_HANDLE_TYPE_OH_NATIVE_BUFFER_BIT_OHOS",
    """   switch (handleType) {
   case VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_FD_BIT:
   case VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT:""",
    """   switch (handleType) {
#ifdef VK_USE_PLATFORM_OHOS
   case VK_EXTERNAL_MEMORY_HANDLE_TYPE_OH_NATIVE_BUFFER_BIT_OHOS:
   case VK_EXTERNAL_MEMORY_HANDLE_TYPE_OHOS_NATIVE_BUFFER_BIT_OHOS:
      flags = VK_EXTERNAL_MEMORY_FEATURE_DEDICATED_ONLY_BIT |
              VK_EXTERNAL_MEMORY_FEATURE_EXPORTABLE_BIT |
              VK_EXTERNAL_MEMORY_FEATURE_IMPORTABLE_BIT;
      compat_flags = export_flags =
         handleType |
         VK_EXTERNAL_MEMORY_HANDLE_TYPE_OH_NATIVE_BUFFER_BIT_OHOS |
         VK_EXTERNAL_MEMORY_HANDLE_TYPE_OHOS_NATIVE_BUFFER_BIT_OHOS |
         VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT;
      break;
#endif
   case VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_FD_BIT:
   case VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT:""",
)

patch_file(
    "src/freedreno/vulkan/tu_formats.cc",
    "VK_STRUCTURE_TYPE_NATIVE_BUFFER_USAGE_OHOS",
    """      case VK_STRUCTURE_TYPE_IMAGE_COMPRESSION_PROPERTIES_EXT:
         compression_props = static_cast<VkImageCompressionPropertiesEXT *>(s);
         break;""",
    """      case VK_STRUCTURE_TYPE_IMAGE_COMPRESSION_PROPERTIES_EXT:
         compression_props = static_cast<VkImageCompressionPropertiesEXT *>(s);
         break;
#ifdef VK_USE_PLATFORM_OHOS
      case VK_STRUCTURE_TYPE_NATIVE_BUFFER_USAGE_OHOS: {
         auto *nb_usage = static_cast<VkNativeBufferUsageOHOS *>(s);
         nb_usage->OHOSNativeBufferUsage = (1ULL << 3) | (1ULL << 8) | (1ULL << 9) | (1ULL << 10);
         break;
      }
#endif""",
)

# 3b. src/vulkan/runtime/vk_queue.h & vk_queue.c: enable anb_semaphore for OHOS WSI too
patch_file(
    "src/vulkan/runtime/vk_queue.h",
    "defined(VK_USE_PLATFORM_OHOS)",
    """   VkSemaphore anb_semaphore;
#endif""",
    """   VkSemaphore anb_semaphore;
#elif defined(VK_USE_PLATFORM_OHOS)
   VkSemaphore anb_semaphore;
#endif""",
)

patch_file(
    "src/vulkan/runtime/vk_queue.c",
    "defined(VK_USE_PLATFORM_OHOS)",
    """#ifdef VK_USE_PLATFORM_ANDROID_KHR
   if (queue->anb_semaphore != VK_NULL_HANDLE) {""",
    """#if defined(VK_USE_PLATFORM_ANDROID_KHR) || defined(VK_USE_PLATFORM_OHOS)
   if (queue->anb_semaphore != VK_NULL_HANDLE) {""",
)

print("==> All OHOS Turnip patches applied cleanly!")
